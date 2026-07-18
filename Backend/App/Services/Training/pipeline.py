"""The distillation training pipeline (pure Python, deterministic).

Reads frozen feature vectors from ``recommendation_features`` (run as super_admin
so it spans tenants for a global model), fits a linear scorecard in logit space by
gradient descent, then validates and registers it as a *shadow* model. Real
repayment labels (M6) will replace the distillation target with actual outcomes;
nothing else in the pipeline changes.
"""
import math
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import ModelKind
from App.Core.errors import ValidationError
from App.Db.models import ModelVersion, RecommendationFeatures
from App.Services import artifact_store, feature_library, model_registry
from App.Services.Scoring.heuristic import HeuristicProvider

FEATURES: List[str] = list(feature_library.SCORECARD_FEATURES)
_EPS = 1e-4


@dataclass
class TrainingResult:
    scorecard: Dict[str, Any]
    metrics: Dict[str, Any]
    n_samples: int
    feature_lib_version: str


def _logit(p: float) -> float:
    p = min(1 - _EPS, max(_EPS, p))
    return math.log(p / (1 - p))


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


# ---- data -------------------------------------------------------------------
def load_training_snapshots(db: Session, *, limit: int = 5000) -> List[RecommendationFeatures]:
    """Frozen feature snapshots, oldest first (deterministic order). Asserts a
    single feature-lib version so train and serve reference the same features."""
    rows = list(db.execute(
        select(RecommendationFeatures)
        .order_by(RecommendationFeatures.created_at, RecommendationFeatures.id)
        .limit(limit)
    ).scalars().all())
    versions = {r.feature_lib_version for r in rows}
    if len(versions) > 1:
        raise ValidationError(
            "snapshots span multiple feature-lib versions: %s" % sorted(versions))
    return rows


def _heuristic_targets(db: Session, vectors: List[Dict[str, Any]]) -> List[float]:
    """Distillation target = the heuristic's probability for each vector."""
    provider = HeuristicProvider()
    mv = db.execute(
        select(ModelVersion).where(ModelVersion.model_kind == ModelKind.HEURISTIC)
    ).scalars().first()
    if mv is None:
        raise ValidationError("no heuristic model to distill from")
    return [provider.score(v, mv).probability_of_repayment for v in vectors]


# ---- fit --------------------------------------------------------------------
def fit_scorecard(
    vectors: List[Dict[str, Any]], targets: List[float],
    *, iters: int = 800, lr: float = 0.3, l2: float = 1e-4,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Deterministic gradient-descent linear fit in logit space, standardized
    internally and folded back to raw-feature weights so the served scorecard
    operates directly on the feature vector."""
    n = len(vectors)
    if n == 0:
        raise ValidationError("no training samples")
    X = [[_num(v.get(f)) for f in FEATURES] for v in vectors]
    y = [_logit(t) for t in targets]

    mean = [sum(row[j] for row in X) / n for j in range(len(FEATURES))]
    std = []
    for j in range(len(FEATURES)):
        var = sum((row[j] - mean[j]) ** 2 for row in X) / n
        std.append(math.sqrt(var) or 1.0)
    Xs = [[(row[j] - mean[j]) / std[j] for j in range(len(FEATURES))] for row in X]

    w = [0.0] * len(FEATURES)
    b = sum(y) / n
    for _ in range(iters):
        gb = 0.0
        gw = [0.0] * len(FEATURES)
        for i in range(n):
            pred = b + sum(w[j] * Xs[i][j] for j in range(len(FEATURES)))
            err = pred - y[i]
            gb += err
            for j in range(len(FEATURES)):
                gw[j] += err * Xs[i][j]
        b -= lr * (gb / n)
        for j in range(len(FEATURES)):
            w[j] -= lr * (gw[j] / n + l2 * w[j])

    # Fold standardization back into raw-space intercept + weights.
    intercept = b - sum(w[j] * mean[j] / std[j] for j in range(len(FEATURES)))
    weights = {FEATURES[j]: round(w[j] / std[j], 8) for j in range(len(FEATURES))}
    scorecard = {"intercept": round(intercept, 8), "weights": weights}

    # Fit quality: mean abs error of the scorecard's probability vs the target.
    abs_err = 0.0
    for i in range(n):
        z = intercept + sum(weights[FEATURES[j]] * X[i][j] for j in range(len(FEATURES)))
        abs_err += abs(_sigmoid(z) - targets[i])
    metrics = {"train_mae": round(abs_err / n, 6), "n_samples": n, "method": "distillation"}
    return scorecard, metrics


def _num(value: Any) -> float:
    v = feature_library.numify(value)
    return 0.0 if v is None else v


# ---- orchestration ----------------------------------------------------------
def train_distilled(
    db: Session, principal: Principal, *,
    store: Optional[artifact_store.ArtifactStore] = None,
    version_label: Optional[str] = None,
) -> ModelVersion:
    """Train a distilled scorecard from the snapshot store and register it as a
    shadow model (never auto-promoted — promotion stays a deliberate step)."""
    snapshots = load_training_snapshots(db)
    if not snapshots:
        raise ValidationError("no feature snapshots to train on")
    vectors = [s.feature_vector for s in snapshots]
    feature_lib_version = snapshots[0].feature_lib_version

    targets = _heuristic_targets(db, vectors)
    scorecard, metrics = fit_scorecard(vectors, targets)
    scorecard["feature_lib_version"] = feature_lib_version
    scorecard["distilled_from"] = "heuristic"
    feature_library.validate_scorecard(scorecard)  # monitor-exclusion + known features

    store = store or artifact_store.default_store()
    label = version_label or ("distilled-scorecard-%s" % uuid.uuid4().hex[:8])
    uri = artifact_store.put_json(store, "models/%s.json" % label, scorecard)

    return model_registry.register_model(
        db, principal, version_label=label, model_kind=ModelKind.TRAINED_GLOBAL,
        artifact_uri=uri, feature_lib_version=feature_lib_version,
        training_data_snapshot_ref="recommendation_features:n=%d" % len(snapshots),
        metrics=metrics,
    )
