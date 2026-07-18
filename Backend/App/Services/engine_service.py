"""The recommendation engine.

Turns a ``pending_assessment`` request into a ``Recommendation`` plus a frozen
``recommendation_features`` snapshot, atomically, referencing the exact model
version and policy version in force. The step order is the corrected sequence
(locked architecture decision): **eligibility → score → horizon cap →
affordability on the FINAL period → amount → approval class**. Computing
affordability on the horizon-capped period — not the originally requested one —
is the bug fix from the source spec: a period shortened for employment horizon
must not have its affordability computed against the longer requested period.

The engine only ever *recommends*. A human makes the binding decision
(``request_service.decide``). Ineligible requests are terminal
(``not_eligible``); everything else lands in ``ready_for_review``.
"""
import datetime
import decimal
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import (
    ApprovalRecommendation,
    AuditAction,
    EligibilityResult,
    EmployeeStatus,
    RequestStatus,
    RiskClassification,
)
from App.Core.errors import ConflictError, NotFoundError
from App.Db.models import (
    Company,
    Employee,
    FinancialObligation,
    Recommendation,
    RecommendationFeatures,
    SalaryAdvanceRequest,
)
from App.Services import (
    audit_service,
    feature_service,
    policy_service,
    scoring_service,
    shadow_service,
)

_CENTS = decimal.Decimal("0.01")

# Fallback thresholds if a policy omits them (kept aligned with DEFAULT_POLICY).
_DEFAULT_RISK_THRESHOLDS = {"low_min": 0.85, "medium_min": 0.70, "high_min": 0.50}
_DEFAULT_APPROVAL_CONFIG = {
    "recommend_approve_min_amount_pct": 0.9,
    "manual_review_below_confidence": 0.6,
}


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _money(value: float) -> decimal.Decimal:
    return decimal.Decimal(str(value)).quantize(_CENTS, rounding=decimal.ROUND_HALF_UP)


@dataclass
class _Sequence:
    horizon_capped_period_months: int
    affordability_cap_amount: float
    recommended_amount: float
    recommended_period_months: int
    caps_applied: Dict[str, Any]


# ---- eligibility ------------------------------------------------------------
def _restriction_blocks(restriction: Optional[Dict[str, Any]], value: Optional[str]) -> bool:
    """Evaluate a {mode: allow|deny, list: [...]} restriction. ``*`` is a wildcard."""
    if not restriction:
        return False
    mode = restriction.get("mode", "allow")
    items = restriction.get("list", []) or []
    if "*" in items and mode == "allow":
        return False
    if mode == "deny":
        return value in items
    # allow mode: block anything not explicitly listed
    return value not in items


def _check_eligibility(
    employee: Employee, derived: Dict[str, Any], policy, active_advances: int
) -> Tuple[bool, List[str]]:
    reasons: List[str] = []

    if employee.status != EmployeeStatus.ACTIVE:
        reasons.append("employee is not active")

    tenure = derived.get("tenure_months")
    min_tenure = policy.min_tenure_months
    if min_tenure is not None and tenure is not None and tenure < min_tenure:
        reasons.append("tenure %d months below minimum %d" % (tenure, min_tenure))

    horizon = derived.get("employment_horizon_months")
    if horizon is not None and horizon < 1:
        reasons.append("no employment horizon remaining to repay")

    if policy.max_concurrent_advances is not None and active_advances >= policy.max_concurrent_advances:
        reasons.append("at or above the concurrent-advance limit (%d)"
                       % policy.max_concurrent_advances)

    if _restriction_blocks(policy.department_restrictions_json, employee.department):
        reasons.append("department is restricted from advances")
    if _restriction_blocks(policy.role_restrictions_json, employee.job_role):
        reasons.append("role is restricted from advances")

    return (len(reasons) == 0), reasons


# ---- horizon -> affordability -> amount (the corrected order) ---------------
def _compute_sequence(request, derived: Dict[str, Any], policy) -> _Sequence:
    requested_period = int(request.requested_period_months)
    requested_amount = float(derived["requested_amount"])

    # 1) Horizon cap FIRST — bound the period by policy max and employment horizon.
    period = requested_period
    caps: Dict[str, Any] = {}
    if policy.max_repayment_period_months is not None:
        period = min(period, int(policy.max_repayment_period_months))
        caps["policy_max_period"] = int(policy.max_repayment_period_months)
    horizon = derived.get("employment_horizon_months")
    if horizon is not None:
        period = min(period, int(horizon))
        caps["employment_horizon_months"] = int(horizon)
    period = max(1, period)
    horizon_capped_period = period

    # 2) Affordability computed on the FINAL (horizon-capped) period.
    disposable = float(derived.get("disposable_income") or 0.0)
    existing = float(derived.get("existing_monthly_deductions") or 0.0)
    pct = float(policy.max_deduction_pct_of_disposable_income or 0.0)
    monthly_capacity = max(0.0, disposable * pct - existing)
    affordability_cap = monthly_capacity * horizon_capped_period

    # 3) Amount = the most restrictive of request, affordability, and policy caps.
    candidates = {"requested": requested_amount, "affordability": affordability_cap}
    if policy.max_advance_amount is not None:
        candidates["policy_max_amount"] = float(policy.max_advance_amount)
    net = derived.get("net_salary")
    if policy.max_advance_pct_of_salary is not None and net:
        candidates["policy_pct_of_salary"] = float(policy.max_advance_pct_of_salary) * float(net)
    recommended_amount = max(0.0, min(candidates.values()))
    caps["amount_candidates"] = {k: round(v, 2) for k, v in candidates.items()}
    caps["binding_amount_cap"] = min(candidates, key=candidates.get)

    return _Sequence(
        horizon_capped_period_months=horizon_capped_period,
        affordability_cap_amount=affordability_cap,
        recommended_amount=recommended_amount,
        recommended_period_months=horizon_capped_period,
        caps_applied=caps,
    )


# ---- classification & approval ----------------------------------------------
def _classify_risk(prob: float, policy) -> RiskClassification:
    t = policy.risk_classification_thresholds_json or _DEFAULT_RISK_THRESHOLDS
    if prob >= t.get("low_min", 0.85):
        return RiskClassification.LOW
    if prob >= t.get("medium_min", 0.70):
        return RiskClassification.MEDIUM
    if prob >= t.get("high_min", 0.50):
        return RiskClassification.HIGH
    return RiskClassification.VERY_HIGH


def _decide_approval(
    risk: RiskClassification, confidence: float, requested_amount: float,
    recommended_amount: float, policy,
) -> Tuple[ApprovalRecommendation, str]:
    cfg = policy.approval_config_json or _DEFAULT_APPROVAL_CONFIG
    min_conf = cfg.get("manual_review_below_confidence", 0.6)
    min_amount_pct = cfg.get("recommend_approve_min_amount_pct", 0.9)

    if confidence < min_conf:
        return ApprovalRecommendation.RECOMMEND_MANUAL_REVIEW, "low model confidence"
    if recommended_amount <= 0:
        return ApprovalRecommendation.RECOMMEND_DECLINE, "no affordable amount"
    if risk == RiskClassification.VERY_HIGH:
        return ApprovalRecommendation.RECOMMEND_DECLINE, "very high risk"
    if risk == RiskClassification.HIGH:
        return ApprovalRecommendation.RECOMMEND_MANUAL_REVIEW, "high risk"

    ratio = (recommended_amount / requested_amount) if requested_amount > 0 else 0.0
    if ratio >= min_amount_pct:
        return ApprovalRecommendation.RECOMMEND_APPROVE, "eligible, affordable, acceptable risk"
    return (ApprovalRecommendation.RECOMMEND_APPROVE_WITH_MODIFICATION,
            "approve at a reduced, affordable amount")


def _proposed_schedule(amount: float, period: int) -> List[Dict[str, Any]]:
    """Equal monthly installments; the final one absorbs rounding remainder."""
    if period <= 0 or amount <= 0:
        return []
    per = _money(amount / period)
    installments = []
    running = decimal.Decimal("0")
    for n in range(1, period + 1):
        due = per if n < period else (_money(amount) - running)
        running += due
        installments.append({"installment_number": n, "amount_due": str(due)})
    return installments


# ---- orchestration ----------------------------------------------------------
def assess(
    db: Session, principal: Principal, request: SalaryAdvanceRequest
) -> Recommendation:
    """Run the full engine for a request and persist the recommendation +
    frozen feature snapshot. Raises if the request is already assessed."""
    existing = db.execute(
        select(Recommendation).where(Recommendation.request_id == request.id)
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("request has already been assessed")

    employee = db.execute(
        select(Employee).where(Employee.id == request.employee_id)
    ).scalar_one_or_none()
    if employee is None:
        raise NotFoundError("employee not found")

    obligations = db.execute(
        select(FinancialObligation).where(
            FinancialObligation.employee_id == employee.id
        )
    ).scalars().all()
    company = db.execute(
        select(Company).where(Company.id == employee.company_id)
    ).scalar_one_or_none()
    policy = policy_service.get_active_policy(db, principal)
    model_version = scoring_service.active_model_version(db, company_id=request.company_id)

    bundle = feature_service.assemble_features(
        employee=employee, requested_amount=request.requested_amount,
        requested_period_months=request.requested_period_months,
        obligations=list(obligations), company=company, policy=policy,
    )

    eligible, elig_reasons = _check_eligibility(
        employee, bundle.derived_features, policy,
        bundle.derived_features.get("active_advance_count", 0),
    )

    rec = Recommendation(
        company_id=request.company_id,
        request_id=request.id,
        model_version_id=model_version.id,
        policy_rules_id=policy.id,
        requested_period_months=int(request.requested_period_months),
    )

    if not eligible:
        rec.eligibility_result = EligibilityResult.NOT_ELIGIBLE
        rec.not_eligible_reasons_json = {"reasons": elig_reasons}
        rec.approval_recommendation = ApprovalRecommendation.RECOMMEND_DECLINE
        rec.status = RequestStatus.NOT_ELIGIBLE
        rec.explanation_json = {
            "eligibility": {"result": "not_eligible", "reasons": elig_reasons},
            "model_version": model_version.version_label,
            "feature_lib_version": bundle.feature_lib_version,
        }
        request.status = RequestStatus.NOT_ELIGIBLE
    else:
        result = scoring_service.score(bundle.feature_vector, model_version=model_version)
        risk = _classify_risk(result.probability_of_repayment, policy)
        seq = _compute_sequence(request, bundle.derived_features, policy)
        approval, rationale = _decide_approval(
            risk, result.confidence, float(bundle.derived_features["requested_amount"]),
            seq.recommended_amount, policy,
        )

        rec.eligibility_result = EligibilityResult.ELIGIBLE
        rec.probability_of_repayment = round(result.probability_of_repayment, 4)
        rec.risk_score = round(result.risk_score, 4)
        rec.risk_classification = risk
        rec.confidence_level = round(result.confidence, 4)
        rec.horizon_capped_period_months = seq.horizon_capped_period_months
        rec.affordability_cap_amount = _money(seq.affordability_cap_amount)
        rec.recommended_amount = _money(seq.recommended_amount)
        rec.recommended_period_months = seq.recommended_period_months
        rec.recommended_schedule_json = {
            "installments": _proposed_schedule(
                seq.recommended_amount, seq.recommended_period_months)
        }
        rec.approval_recommendation = approval
        rec.status = RequestStatus.READY_FOR_REVIEW
        rec.explanation_json = {
            "eligibility": {"result": "eligible", "reasons": []},
            "score": {
                "probability_of_repayment": rec.probability_of_repayment,
                "risk_score": rec.risk_score,
                "risk_classification": risk.value,
                "confidence": rec.confidence_level,
                "reasons": result.reasons,
            },
            "sequence": {
                "requested_period_months": int(request.requested_period_months),
                "horizon_capped_period_months": seq.horizon_capped_period_months,
                "affordability_cap_amount": round(seq.affordability_cap_amount, 2),
                "caps_applied": seq.caps_applied,
            },
            "amount": {
                "recommended_amount": round(seq.recommended_amount, 2),
                "recommended_period_months": seq.recommended_period_months,
            },
            "approval": {"recommendation": approval.value, "rationale": rationale},
            "model_version": model_version.version_label,
            "feature_lib_version": bundle.feature_lib_version,
        }
        request.status = RequestStatus.READY_FOR_REVIEW

    db.add(rec)
    db.flush()  # assign rec.id for the snapshot FK

    snapshot = RecommendationFeatures(
        company_id=request.company_id,
        recommendation_id=rec.id,
        request_id=request.id,
        feature_vector=bundle.feature_vector,
        derived_features=bundle.derived_features,
        policy_inputs=bundle.policy_inputs,
        provenance=bundle.provenance,
        feature_lib_version=bundle.feature_lib_version,
        monitor_excluded_asserted=bundle.monitor_excluded,
    )
    db.add(snapshot)
    db.flush()

    # Champion + shadow (challenger) scores, for offline comparison. Only for
    # scored (eligible) recommendations, and strictly non-critical: a failing
    # challenger never affects the decision just committed.
    if eligible:
        shadow_service.record_scores(db, rec, bundle.feature_vector)

    audit_service.record_event(
        db, company_id=request.company_id, actor_user_id=principal.user_id,
        action=AuditAction.CREATE, entity_type="recommendation", entity_id=rec.id,
        detail={"event": "assessment_completed", "request_id": str(request.id),
                "eligibility": rec.eligibility_result.value,
                "approval": rec.approval_recommendation.value,
                "model_version": model_version.version_label},
    )
    return rec
