"""Platt calibration: fit ``z' = a*z + b`` against real labels.

M5 shipped ``CalibratedProvider`` with an identity calibration (a=1, b=0) waiting
for labels. Here we fit (a, b) by 1-D logistic regression of the realized outcome
on the base model's logit, over a dataset's validation split, and register the
result as a ``trained_calibrated`` shadow model. Serving is unchanged — this turns
calibration from a code change into a data step, exactly as designed. Pure Python.
"""
import uuid
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import ModelKind
from App.Core.errors import ValidationError
from App.Db.models import ModelVersion
from App.Services import artifact_store, dataset_service, metrics, model_registry
from App.Services.Scoring.scorecard import linear_score


def _base_scorecard(store, mv: ModelVersion) -> dict:
    if not mv.artifact_uri:
        raise ValidationError("base model has no artifact to calibrate")
    art = artifact_store.get_json(store, mv.artifact_uri)
    # Accept a raw scorecard or an already-calibrated artifact's base.
    return art.get("base", art)


def fit_platt(
    z_values: List[float], labels: List[int], *,
    iters: int = 2000, lr: float = 0.1, l2: float = 1e-5,
) -> Tuple[float, float, dict]:
    """1-D weighted logistic fit of P(good) = sigmoid(a*z + b)."""
    n = len(z_values)
    if n == 0:
        raise ValidationError("no samples to calibrate on")
    y = [float(v) for v in labels]
    n_pos, n_neg = sum(y), n - sum(y)
    if n_pos == 0 or n_neg == 0:
        raise ValidationError("calibration split must contain both classes")
    w_pos, w_neg = n / (2 * n_pos), n / (2 * n_neg)
    sw = [w_pos if yi == 1.0 else w_neg for yi in y]
    w_total = sum(sw)

    a, b = 1.0, 0.0
    for _ in range(iters):
        ga = gb = 0.0
        for zi, yi, wi in zip(z_values, y, sw):
            p = metrics.sigmoid(a * zi + b)
            err = (p - yi) * wi
            ga += err * zi
            gb += err
        a -= lr * (ga / w_total + l2 * a)
        b -= lr * (gb / w_total)

    probs = [metrics.sigmoid(a * zi + b) for zi in z_values]
    ylab = [int(v) for v in y]
    m = {"method": "platt", "n_samples": n,
         "cal_log_loss": metrics.log_loss(probs, ylab),
         "cal_ece": metrics.ece(probs, ylab), "a": round(a, 6), "b": round(b, 6)}
    return round(a, 8), round(b, 8), m


def calibrate_model(
    db: Session, principal: Principal, base_model_version_id: uuid.UUID,
    dataset_id: uuid.UUID, *,
    store: Optional[artifact_store.ArtifactStore] = None,
    version_label: Optional[str] = None, split: str = "validation",
) -> ModelVersion:
    """Fit calibration for a base scorecard from a dataset split and register a
    calibrated shadow model."""
    base = model_registry.get_model(db, base_model_version_id)
    store = store or artifact_store.default_store()
    base_card = _base_scorecard(store, base)

    rows = dataset_service.training_rows(db, dataset_id, split=split)
    z_values, labels = [], []
    for vec, is_good in rows:
        z, _, _ = linear_score(base_card, vec)
        z_values.append(z)
        labels.append(1 if is_good else 0)

    a, b, m = fit_platt(z_values, labels)
    artifact = {
        "base": {"intercept": base_card.get("intercept", 0.0),
                 "weights": base_card.get("weights", {})},
        "calibration": {"a": a, "b": b},
        "feature_lib_version": base.feature_lib_version,
        "calibrated_from": base.version_label,
        "dataset_id": str(dataset_id),
    }
    label = version_label or ("calibrated-%s" % uuid.uuid4().hex[:8])
    uri = artifact_store.put_json(store, "models/%s.json" % label, artifact)
    m["dataset_id"] = str(dataset_id)
    return model_registry.register_model(
        db, principal, version_label=label, model_kind=ModelKind.TRAINED_CALIBRATED,
        artifact_uri=uri, company_id=base.company_id,
        feature_lib_version=base.feature_lib_version,
        training_data_snapshot_ref="dataset:%s" % dataset_id, metrics=m,
    )
