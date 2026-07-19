"""Model performance & outcome monitoring: predicted-vs-realized on out-of-time
labeled data.

Every model in the registry produced a probability_of_repayment for each request;
M6 supplies the realized label. Joining them on a dataset's *validation* (later-in-
time) split gives an honest forward estimate — discrimination (AUC/KS/Gini),
calibration (Brier/ECE/reliability), and a champion-vs-challenger comparison that
gates promotion. Predictions are recomputed by scoring each member's frozen
feature vector with the model, so any registered model (even one never served) can
be evaluated.

Also exposes decision-quality analytics: did human overrides out- or
under-perform the engine on realized outcomes? — oversight the labels make
possible.
"""
import dataclasses
import datetime
import uuid
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import HumanDecision, LabelOutcome
from App.Core.errors import ValidationError
from App.Db.models import (
    ModelEvaluation,
    OutcomeLabel,
    Recommendation,
    TrainingDatasetMember,
)
from App.Services import dataset_service, label_service, metrics, model_registry, scoring_service

# Minimum validation samples for an evaluation to be gate-eligible. Kept low so the
# mechanism is testable; a production deployment would raise this materially.
MIN_EVAL_SAMPLES = 1
# AUC tolerance: a challenger must at least match the champion (within noise).
_AUC_EPS = 1e-6


@dataclasses.dataclass
class ModelMetrics:
    model_version_id: uuid.UUID
    dataset_id: uuid.UUID
    split: str
    metrics: Dict[str, object]


def _predict_labeled(
    db: Session, model_version_id: uuid.UUID, dataset_id: uuid.UUID, split: str,
) -> Tuple[List[float], List[int]]:
    """(probs, labels) for a split: score each member's frozen vector with the
    model, and take the realized outcome (1 = good)."""
    mv = model_registry.get_model(db, model_version_id)
    rows = dataset_service.training_rows(db, dataset_id, split=split)
    probs: List[float] = []
    labels: List[int] = []
    for vec, is_good in rows:
        result = scoring_service.score(vec, model_version=mv)
        probs.append(float(result.probability_of_repayment))
        labels.append(1 if is_good else 0)
    return probs, labels


def evaluate_model(
    db: Session, model_version_id: uuid.UUID, dataset_id: uuid.UUID, *,
    split: str = "validation",
) -> ModelMetrics:
    dataset_service.get(db, dataset_id)  # existence gate
    probs, labels = _predict_labeled(db, model_version_id, dataset_id, split)
    return ModelMetrics(model_version_id=model_version_id, dataset_id=dataset_id,
                        split=split, metrics=metrics.summary(probs, labels))


def champion_challenger(
    db: Session, dataset_id: uuid.UUID, challenger_id: uuid.UUID, *,
    baseline_id: Optional[uuid.UUID] = None, split: str = "validation",
) -> Dict[str, object]:
    """Side-by-side metrics for a challenger vs the current champion (or an
    explicit baseline)."""
    challenger = model_registry.get_model(db, challenger_id)
    if baseline_id is None:
        baseline = model_registry.get_active_model(db, company_id=challenger.company_id)
    else:
        baseline = model_registry.get_model(db, baseline_id)
    chal = evaluate_model(db, challenger_id, dataset_id, split=split)
    base = evaluate_model(db, baseline.id, dataset_id, split=split)
    return {
        "dataset_id": str(dataset_id), "split": split,
        "challenger": {"model_version_id": str(challenger_id), **chal.metrics},
        "baseline": {"model_version_id": str(baseline.id), **base.metrics},
        "delta_auc": round(float(chal.metrics["auc"]) - float(base.metrics["auc"]), 6),
    }


def _verdict(chal: Dict[str, object], base: Dict[str, object]) -> Tuple[str, bool]:
    n = int(chal["n"])
    chal_auc, base_auc = float(chal["auc"]), float(base["auc"])
    enough = n >= MIN_EVAL_SAMPLES
    if not enough:
        return "insufficient_data", False
    if chal_auc > base_auc + _AUC_EPS:
        return "beats_champion", True
    if chal_auc < base_auc - _AUC_EPS:
        return "worse", False
    return "inconclusive", chal_auc >= base_auc - _AUC_EPS and enough


def create_evaluation(
    db: Session, principal: Principal, model_version_id: uuid.UUID, dataset_id: uuid.UUID, *,
    split: str = "validation",
) -> ModelEvaluation:
    """Evaluate a model against a dataset's validation split vs the champion, and
    persist an immutable, gate-bearing report."""
    challenger = model_registry.get_model(db, model_version_id)
    baseline = model_registry.get_active_model(db, company_id=challenger.company_id)
    chal = evaluate_model(db, model_version_id, dataset_id, split=split).metrics
    base = evaluate_model(db, baseline.id, dataset_id, split=split).metrics
    verdict, passed = _verdict(chal, base)

    evaluation = ModelEvaluation(
        model_version_id=model_version_id, dataset_id=dataset_id,
        baseline_model_version_id=baseline.id, split=split,
        metrics_json=chal, comparison_json={
            "baseline": base,
            "delta_auc": round(float(chal["auc"]) - float(base["auc"]), 6),
            "delta_brier": round(float(chal["brier"]) - float(base["brier"]), 6),
        },
        verdict=verdict, passed_gate=passed, created_by=principal.user_id,
    )
    db.add(evaluation)
    db.flush()
    return evaluation


def list_evaluations(db: Session, model_version_id: uuid.UUID) -> List[ModelEvaluation]:
    return list(db.execute(
        select(ModelEvaluation).where(ModelEvaluation.model_version_id == model_version_id)
        .order_by(ModelEvaluation.created_at.desc())
    ).scalars().all())


# ---- decision-quality analytics ---------------------------------------------
def decision_quality(
    db: Session, *, definition_version: Optional[int] = None,
    company_id: Optional[uuid.UUID] = None,
) -> Dict[str, object]:
    """Approval/override rates and whether overrides out-/under-performed the
    engine on realized (mature) outcomes."""
    labels = label_service.latest_mature_labels(
        db, definition_version=definition_version, company_id=company_id)
    if not labels:
        # Still report decision counts even with no matured outcomes yet.
        recs = _decided_recs(db, company_id)
        return {**_decision_counts(recs), "labeled": 0,
                "override_bad_rate": None, "non_override_bad_rate": None}

    recs = {r.id: r for r in _decided_recs(db, company_id)}
    override_bad = override_total = normal_bad = normal_total = 0
    for rec_id, lbl in labels.items():
        rec = recs.get(rec_id)
        if rec is None:
            continue
        is_bad = 1 if lbl.outcome == LabelOutcome.BAD else 0
        if rec.override_flag:
            override_total += 1
            override_bad += is_bad
        else:
            normal_total += 1
            normal_bad += is_bad

    return {
        **_decision_counts(list(recs.values())),
        "labeled": len(labels),
        "override_bad_rate": round(override_bad / override_total, 4) if override_total else None,
        "non_override_bad_rate": round(normal_bad / normal_total, 4) if normal_total else None,
        "override_count": override_total,
    }


def _decided_recs(db: Session, company_id: Optional[uuid.UUID]) -> List[Recommendation]:
    stmt = select(Recommendation).where(Recommendation.human_decision.is_not(None))
    if company_id is not None:
        stmt = stmt.where(Recommendation.company_id == company_id)
    return list(db.execute(stmt).scalars().all())


def _decision_counts(recs: List[Recommendation]) -> Dict[str, object]:
    total = len(recs)
    approved = sum(1 for r in recs if r.human_decision in
                   (HumanDecision.APPROVED, HumanDecision.MODIFIED))
    overrides = sum(1 for r in recs if r.override_flag)
    return {
        "decided": total,
        "approved": approved,
        "approval_rate": round(approved / total, 4) if total else None,
        "overrides": overrides,
        "override_rate": round(overrides / total, 4) if total else None,
    }
