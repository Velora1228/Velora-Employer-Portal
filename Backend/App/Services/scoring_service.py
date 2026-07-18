"""The scoring interface and its v0 heuristic implementation.

This is the seam M5 will grow into: ``score()`` is the stable contract (features
in, a calibrated repayment probability + risk + confidence out), and every score
is stamped with the ``model_versions`` row it came from so recommendations stay
auditable across model changes. Until real repayment labels mature, v0 is a
transparent, deterministic heuristic registered as the active ``heuristic`` model
version (seeded in migration 0004). Swapping in a trained model later means a new
``model_versions`` row and a new ``score()`` body — nothing else in the engine
changes.

The heuristic is intentionally explainable: each adjustment carries a human-
readable reason that flows into the recommendation's explanation.
"""
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.enums import ModelStatus
from App.Core.errors import AppError
from App.Db.models import ModelVersion


class ScoringUnavailable(AppError):
    status_code = 503
    code = "scoring_unavailable"


@dataclass
class ScoreResult:
    probability_of_repayment: float   # [0, 1]
    risk_score: float                 # [0, 1], higher = riskier
    confidence: float                 # [0, 1]
    model_version_id: uuid.UUID
    model_version_label: str
    reasons: List[str] = field(default_factory=list)


def active_model_version(db: Session) -> ModelVersion:
    """The model version scoring runs under. Prefers the active row; falls back to
    the newest so a recommendation always references a real model version."""
    mv = db.execute(
        select(ModelVersion)
        .where(ModelVersion.status == ModelStatus.ACTIVE)
        .order_by(ModelVersion.created_at.desc())
    ).scalars().first()
    if mv is None:
        raise ScoringUnavailable("no active model version is registered")
    return mv


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def score(
    feature_vector: Dict[str, Any],
    *,
    model_version: ModelVersion,
) -> ScoreResult:
    """Heuristic v0: a deterministic repayment-probability estimate.

    Reads only allowed features (the vector never contains protected
    characteristics — see ``feature_service``). Returns a probability, a derived
    risk score, a data-completeness confidence, and the reasons behind them."""
    prob = 0.90
    reasons: List[str] = []

    if feature_vector.get("notice"):
        prob -= 0.40
        reasons.append("employee is serving notice")
    horizon = feature_vector.get("employment_horizon_months")
    if horizon is not None and horizon < 12:
        prob -= 0.10
        reasons.append("short employment horizon (<12 months)")
    if feature_vector.get("probation"):
        prob -= 0.15
        reasons.append("employee is on probation")

    tenure = feature_vector.get("tenure_months")
    if tenure is not None:
        if tenure < 6:
            prob -= 0.10
            reasons.append("low tenure (<6 months)")
        elif tenure >= 24:
            prob += 0.05
            reasons.append("long tenure (>=24 months)")

    dedn = feature_vector.get("existing_deduction_ratio")
    if dedn is not None:
        if dedn > 0.35:
            prob -= 0.20
            reasons.append("high existing deduction load (>35% of net)")
        elif dedn > 0.20:
            prob -= 0.10
            reasons.append("elevated existing deduction load (>20% of net)")

    ratio = feature_vector.get("advance_to_net_ratio")
    if ratio is not None:
        if ratio > 1.0:
            prob -= 0.20
            reasons.append("advance exceeds one month of net salary")
        elif ratio > 0.5:
            prob -= 0.10
            reasons.append("advance exceeds half of monthly net salary")

    if (feature_vector.get("active_advance_count") or 0) > 0:
        prob -= 0.10
        reasons.append("has an active outstanding advance")

    if feature_vector.get("employment_type") in ("contract", "part_time"):
        prob -= 0.05
        reasons.append("non-permanent employment type")

    default_rate = feature_vector.get("employer_historical_default_rate")
    if default_rate:
        penalty = _clamp(float(default_rate), 0.0, 0.10)
        prob -= penalty
        if penalty > 0:
            reasons.append("employer has elevated historical default rate")

    prob = _clamp(prob, 0.02, 0.99)
    risk = _clamp(1.0 - prob, 0.0, 1.0)

    # Confidence reflects data completeness, not the probability itself.
    confidence = 0.85
    if feature_vector.get("net_salary") is None:
        confidence -= 0.35
        reasons.append("no salary data reduces confidence")
    if tenure is None:
        confidence -= 0.15
    confidence = _clamp(confidence, 0.10, 0.95)

    return ScoreResult(
        probability_of_repayment=round(prob, 4),
        risk_score=round(risk, 4),
        confidence=round(confidence, 4),
        model_version_id=model_version.id,
        model_version_label=model_version.version_label,
        reasons=reasons,
    )
