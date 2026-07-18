"""Shadow scoring (champion / challenger).

After the engine produces a recommendation with the *champion* model, this records
that champion score plus a score from every *shadow* model in scope — challengers
being evaluated before promotion. Shadow scores never touch the decision: they are
written for offline comparison only, and any failure in a challenger is swallowed
so a broken candidate model can never break a real assessment.

This is the evidence base for promoting a challenger once repayment labels mature
(M6): the champion and challengers all scored the same frozen feature vectors.
"""
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.enums import ModelStatus
from App.Db.models import ModelScore, ModelVersion, Recommendation
from App.Services import scoring_service


def _shadow_models(db: Session, company_id: uuid.UUID) -> List[ModelVersion]:
    """Shadow models that apply to this company: its own plus global shadows."""
    return list(db.execute(
        select(ModelVersion).where(
            ModelVersion.status == ModelStatus.SHADOW,
            (ModelVersion.company_id == company_id)
            | (ModelVersion.company_id.is_(None)),
        )
    ).scalars().all())


def _add_score(db: Session, rec: Recommendation, *, model_version_id, role,
               prob, risk, confidence, is_calibrated, explanation) -> None:
    db.add(ModelScore(
        company_id=rec.company_id, recommendation_id=rec.id, request_id=rec.request_id,
        model_version_id=model_version_id, role=role,
        probability_of_repayment=prob, risk_score=risk, confidence=confidence,
        is_calibrated=is_calibrated, explanation_json=explanation,
    ))


def record_scores(db: Session, rec: Recommendation, feature_vector: Dict[str, Any]) -> None:
    """Persist the champion score + a shadow score per challenger model. Best
    effort: never raises into the caller (the decision path)."""
    try:
        _add_score(
            db, rec, model_version_id=rec.model_version_id, role="champion",
            prob=rec.probability_of_repayment, risk=rec.risk_score,
            confidence=rec.confidence_level, is_calibrated=None,
            explanation=(rec.explanation_json or {}).get("score"),
        )
        for mv in _shadow_models(db, rec.company_id):
            try:
                res = scoring_service.score(feature_vector, model_version=mv)
                _add_score(
                    db, rec, model_version_id=mv.id, role="shadow",
                    prob=res.probability_of_repayment, risk=res.risk_score,
                    confidence=res.confidence, is_calibrated=res.is_calibrated,
                    explanation={"reasons": res.reasons,
                                 "feature_contributions": res.feature_contributions},
                )
            except Exception:  # noqa: BLE001 — a broken challenger must not matter
                continue
        db.flush()
    except Exception:  # noqa: BLE001 — shadow scoring is never critical to a decision
        return


def list_scores(db: Session, request_id: uuid.UUID) -> List[ModelScore]:
    return list(db.execute(
        select(ModelScore).where(ModelScore.request_id == request_id)
        .order_by(ModelScore.role, ModelScore.created_at)
    ).scalars().all())
