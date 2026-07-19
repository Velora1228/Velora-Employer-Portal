"""The training pipeline (pure Python, deterministic).

Two paths share one linear-scorecard fitter and one registration step:

* **Distillation** (M5, cold-start) — fits to the heuristic's own probabilities.
  Kept for when too few real labels have matured to train a credible model.
* **Supervised on labels** (M6) — fits to real repayment outcomes drawn from an
  immutable ``training_datasets`` manifest (train split only), with class
  weighting for the rare class and a minimum-per-class gate that refuses to
  register a model on too little signal (the heuristic then stays champion).

Both register a *shadow* model — promotion stays a deliberate, evaluation-gated
step (Phase 5). Serving stays dependency-free; this stays pure Python.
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
from App.Services import artifact_store, dataset_service, feature_library, metrics, model_registry
from App.Services.Scoring.heuristic import HeuristicProvider

FEATURES: List[str] = list(feature_library.SCORECARD_FEATURES)
_EPS = 1e-4

# Minimum matured labels of EACH class in the train split to register a supervised
# model. Below this the pipeline refuses and the heuristic remains champion — no
# pretend model on too little signal.
MIN_TRAIN_PER_CLASS = 1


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


# ---- supervised fit on real labels (M6) -------------------------------------
def fit_labels(
    vectors: List[Dict[str, Any]], labels: List[bool],
    *, iters: int = 1500, lr: float = 0.3, l2: float = 1e-4, class_weight: bool = True,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Deterministic weighted logistic-regression fit (cross-entropy) on binary
    outcomes. ``label`` True = GOOD (positive class = probability_of_repayment).
    Class weighting counters the rare class so it isn't ignored. Standardized
    internally, then folded back to raw-feature weights for dependency-free
    serving — same artifact shape as the distilled scorecard."""
    n = len(vectors)
    if n == 0:
        raise ValidationError("no training samples")
    X = [[_num(v.get(f)) for f in FEATURES] for v in vectors]
    y = [1.0 if lab else 0.0 for lab in labels]
    n_pos = sum(y)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        raise ValidationError("training split must contain both good and bad labels")
    if class_weight:
        w_pos, w_neg = n / (2 * n_pos), n / (2 * n_neg)
    else:
        w_pos = w_neg = 1.0
    sw = [w_pos if yi == 1.0 else w_neg for yi in y]
    w_total = sum(sw)

    mean = [sum(row[j] for row in X) / n for j in range(len(FEATURES))]
    std = []
    for j in range(len(FEATURES)):
        var = sum((row[j] - mean[j]) ** 2 for row in X) / n
        std.append(math.sqrt(var) or 1.0)
    Xs = [[(row[j] - mean[j]) / std[j] for j in range(len(FEATURES))] for row in X]

    w = [0.0] * len(FEATURES)
    b = 0.0
    for _ in range(iters):
        gb = 0.0
        gw = [0.0] * len(FEATURES)
        for i in range(n):
            p = metrics.sigmoid(b + sum(w[j] * Xs[i][j] for j in range(len(FEATURES))))
            err = (p - y[i]) * sw[i]
            gb += err
            for j in range(len(FEATURES)):
                gw[j] += err * Xs[i][j]
        b -= lr * (gb / w_total)
        for j in range(len(FEATURES)):
            w[j] -= lr * (gw[j] / w_total + l2 * w[j])

    intercept = b - sum(w[j] * mean[j] / std[j] for j in range(len(FEATURES)))
    weights = {FEATURES[j]: round(w[j] / std[j], 8) for j in range(len(FEATURES))}
    scorecard = {"intercept": round(intercept, 8), "weights": weights}

    probs = [metrics.sigmoid(intercept + sum(weights[FEATURES[j]] * X[i][j]
             for j in range(len(FEATURES)))) for i in range(n)]
    ylab = [int(v) for v in y]
    m = {
        "method": "supervised", "n_samples": n,
        "n_good": int(n_pos), "n_bad": int(n_neg),
        "train_auc": metrics.auc(probs, ylab), "train_log_loss": metrics.log_loss(probs, ylab),
        "train_brier": metrics.brier(probs, ylab),
    }
    return scorecard, m


def train_on_dataset(
    db: Session, principal: Principal, dataset_id: uuid.UUID, *,
    store: Optional[artifact_store.ArtifactStore] = None,
    version_label: Optional[str] = None,
    min_per_class: int = MIN_TRAIN_PER_CLASS,
) -> ModelVersion:
    """Train a supervised scorecard from a sealed dataset's train split and
    register it as a shadow model. Refuses on too little signal (gate)."""
    dataset = dataset_service.get(db, dataset_id)
    rows = dataset_service.training_rows(db, dataset_id, split="train")
    n_good = sum(1 for _, good in rows if good)
    n_bad = len(rows) - n_good
    if n_good < min_per_class or n_bad < min_per_class:
        raise ValidationError(
            "insufficient matured labels to train (train good=%d, bad=%d; need >= %d "
            "of each) — heuristic remains champion" % (n_good, n_bad, min_per_class))

    vectors = [v for v, _ in rows]
    labels = [good for _, good in rows]
    scorecard, m = fit_labels(vectors, labels)
    scorecard["feature_lib_version"] = dataset.feature_lib_version
    scorecard["trained_on"] = "labels"
    scorecard["dataset_id"] = str(dataset.id)
    feature_library.validate_scorecard(scorecard)
    m["dataset_id"] = str(dataset.id)
    m["dataset_label"] = dataset.dataset_label

    store = store or artifact_store.default_store()
    label = version_label or ("labeled-scorecard-%s" % uuid.uuid4().hex[:8])
    uri = artifact_store.put_json(store, "models/%s.json" % label, scorecard)
    return model_registry.register_model(
        db, principal, version_label=label, model_kind=ModelKind.TRAINED_GLOBAL,
        artifact_uri=uri, feature_lib_version=dataset.feature_lib_version,
        training_data_snapshot_ref="dataset:%s" % dataset.id, metrics=m,
    )
