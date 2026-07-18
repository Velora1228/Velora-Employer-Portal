"""Train/serve skew and score drift monitoring.

Skew: recompute a recommendation's feature vector from the current raw entities
(using the *same* frozen policy version it was decided under) and diff it against
the stored snapshot. A clean recommendation matches exactly; a mismatch flags
either a feature-code change (true train/serve skew) or upstream data change.

Drift: the Population Stability Index (PSI) between two time windows of a model's
scores — the standard signal that the world has moved under a model.
"""
import datetime
import math
import uuid
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.errors import NotFoundError
from App.Db.models import (
    Company,
    Employee,
    FinancialObligation,
    ModelScore,
    PolicyRules,
    Recommendation,
    RecommendationFeatures,
    SalaryAdvanceRequest,
)
from App.Services import feature_library


def _eq(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return a is b or a == b
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return a == b


def check_request_skew(db: Session, request_id: uuid.UUID) -> Dict[str, Any]:
    rec = db.execute(
        select(Recommendation).where(Recommendation.request_id == request_id)
    ).scalar_one_or_none()
    if rec is None:
        raise NotFoundError("no recommendation for this request")
    snapshot = db.execute(
        select(RecommendationFeatures).where(
            RecommendationFeatures.recommendation_id == rec.id)
    ).scalar_one_or_none()
    if snapshot is None:
        raise NotFoundError("no feature snapshot for this recommendation")

    request = db.execute(
        select(SalaryAdvanceRequest).where(SalaryAdvanceRequest.id == request_id)
    ).scalar_one()
    employee = db.execute(
        select(Employee).where(Employee.id == request.employee_id)
    ).scalar_one()
    obligations = list(db.execute(
        select(FinancialObligation).where(
            FinancialObligation.employee_id == employee.id)
    ).scalars().all())
    company = db.execute(
        select(Company).where(Company.id == employee.company_id)
    ).scalar_one_or_none()
    # Use the exact policy version the decision referenced, to isolate feature
    # skew from later policy changes.
    policy = db.execute(
        select(PolicyRules).where(PolicyRules.id == rec.policy_rules_id)
    ).scalar_one()

    recomputed = feature_library.recompute_from_raw(
        employee=employee, requested_amount=request.requested_amount,
        requested_period_months=request.requested_period_months,
        obligations=obligations, company=company, policy=policy,
    ).feature_vector
    frozen = snapshot.feature_vector

    diffs: List[Dict[str, Any]] = []
    for key in sorted(set(frozen) | set(recomputed)):
        if not _eq(frozen.get(key), recomputed.get(key)):
            diffs.append({"feature": key, "snapshot": frozen.get(key),
                          "recomputed": recomputed.get(key)})
    return {"recommendation_id": str(rec.id), "matched": len(diffs) == 0,
            "diffs": diffs, "feature_lib_version": snapshot.feature_lib_version}


# ---- drift (PSI) ------------------------------------------------------------
def psi(baseline: List[float], current: List[float], *,
        bins: int = 10, lo: float = 0.0, hi: float = 1.0) -> float:
    """Population Stability Index over fixed [lo, hi] bins (probabilities)."""
    def dist(values: List[float]) -> List[float]:
        counts = [0] * bins
        for v in values:
            v = min(hi, max(lo, float(v)))
            idx = min(bins - 1, int((v - lo) / (hi - lo) * bins))
            counts[idx] += 1
        total = len(values) or 1
        return [c / total for c in counts]

    b, c = dist(baseline), dist(current)
    eps = 1e-6
    return round(sum((c[i] - b[i]) * math.log((c[i] + eps) / (b[i] + eps))
                     for i in range(bins)), 6)


def score_drift(db: Session, model_version_id: uuid.UUID,
                split_at: datetime.datetime) -> Dict[str, Any]:
    """PSI of a model's repayment-probability scores before vs after ``split_at``."""
    rows = db.execute(
        select(ModelScore).where(ModelScore.model_version_id == model_version_id)
        .order_by(ModelScore.created_at)
    ).scalars().all()
    baseline = [float(r.probability_of_repayment) for r in rows
                if r.probability_of_repayment is not None and r.created_at < split_at]
    current = [float(r.probability_of_repayment) for r in rows
               if r.probability_of_repayment is not None and r.created_at >= split_at]
    value = psi(baseline, current) if baseline and current else None
    return {"model_version_id": str(model_version_id), "psi": value,
            "n_baseline": len(baseline), "n_current": len(current)}
