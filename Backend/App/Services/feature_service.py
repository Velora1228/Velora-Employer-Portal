"""Decision-time feature assembly.

Pure functions: the engine loads the rows (employee, request, active obligations,
company, policy) inside its RLS session and passes them here. Keeping this free of
DB access makes the feature contract easy to test and — crucially — makes the
``[MONITOR]`` exclusion a *structural* guarantee: this module is never handed the
protected-characteristics table and asserts none of its fields leak into the
vector. The output is what gets frozen into ``recommendation_features`` so any
past decision is reproducible and later checkable for train/serve skew.
"""
import datetime
import decimal
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from App.Core.enums import ObligationStatus, ObligationType
from App.Db.models import Company, Employee, FinancialObligation, PolicyRules

FEATURE_LIB_VERSION = "m4.feature-lib.v1"

# Protected characteristics that must NEVER appear as model inputs. Asserted at
# assembly time as defense-in-depth on top of the RLS quarantine.
MONITOR_FIELDS = frozenset(
    {"age_band", "gender", "marital_status", "dependents_count", "education_level"}
)

# Policy fields captured in the snapshot so a decision records the exact rules it
# was made under (the engine reads them from the policy row directly).
_POLICY_SNAPSHOT_FIELDS = (
    "max_advance_amount",
    "max_advance_pct_of_salary",
    "min_tenure_months",
    "max_repayment_period_months",
    "max_deduction_pct_of_disposable_income",
    "max_concurrent_advances",
)


@dataclass
class FeatureBundle:
    feature_vector: Dict[str, Any]       # the model's view (scoring inputs)
    derived_features: Dict[str, Any]      # engine arithmetic inputs
    policy_inputs: Dict[str, Any]         # policy rules snapshot
    provenance: Dict[str, Any]            # per-field {source, last_updated_at}
    feature_lib_version: str = FEATURE_LIB_VERSION
    monitor_excluded: bool = True
    reasons: List[str] = field(default_factory=list)  # data-quality notes


def _f(value: Any) -> Optional[float]:
    """Coerce Decimal/int/None to float (or None)."""
    if value is None:
        return None
    if isinstance(value, decimal.Decimal):
        return float(value)
    return float(value)


def _today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def _months_between(start: datetime.date, end: datetime.date) -> int:
    """Whole months from ``start`` to ``end`` (floored at 0)."""
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(0, months)


def _tenure_months(employee: Employee) -> Optional[int]:
    if employee.date_of_joining is None:
        return None
    return _months_between(employee.date_of_joining, _today())


def _horizon_months(employee: Employee) -> Optional[int]:
    """Months of employment certainty remaining — the earliest of contract end /
    resignation date. ``None`` means open-ended (no known end)."""
    today = _today()
    ends = [d for d in (employee.contract_end_date, employee.resignation_date)
            if d is not None]
    if not ends:
        return None
    return min(_months_between(today, d) for d in ends)


def assemble_features(
    *,
    employee: Employee,
    requested_amount: Any,
    requested_period_months: int,
    obligations: List[FinancialObligation],
    company: Optional[Company],
    policy: PolicyRules,
) -> FeatureBundle:
    """Build the frozen feature snapshot for one request."""
    reasons: List[str] = []

    net = _f(employee.net_salary)
    gross = _f(employee.gross_salary)
    if net is None:
        net = gross  # fall back to gross if net take-home is not recorded
        if net is not None:
            reasons.append("net_salary missing; used gross_salary")
    if net is None:
        reasons.append("no salary on record")

    active_obligations = [o for o in obligations if _is_active(o)]
    # ALL active obligations reduce repayment capacity...
    existing_monthly = sum(_f(o.monthly_deduction) or 0.0 for o in active_obligations)
    # ...but only prior Velora advances count toward the concurrent-advance limit.
    active_advance_count = sum(
        1 for o in active_obligations if o.obligation_type == ObligationType.PRIOR_ADVANCE
    )

    tenure = _tenure_months(employee)
    horizon = _horizon_months(employee)
    amount = _f(requested_amount) or 0.0

    disposable_income = net if net is not None else 0.0
    advance_to_net = (amount / net) if net else None
    existing_deduction_ratio = (existing_monthly / net) if net else None

    # ---- the model's view (scoring inputs) ----------------------------------
    feature_vector: Dict[str, Any] = {
        "tenure_months": tenure,
        "net_salary": net,
        "gross_salary": gross,
        "employment_type": employee.employment_type.value if employee.employment_type else None,
        "probation": bool(employee.probation_status),
        "notice": bool(employee.notice_flag),
        "employment_horizon_months": horizon,
        "advance_to_net_ratio": advance_to_net,
        "existing_deduction_ratio": existing_deduction_ratio,
        "active_advance_count": active_advance_count,
        "employer_financial_health_flag": company.employer_financial_health_flag if company else None,
        "employer_historical_default_rate": _f(company.historical_default_rate) if company else None,
    }
    _assert_no_monitor_fields(feature_vector)

    # ---- engine arithmetic inputs -------------------------------------------
    derived_features: Dict[str, Any] = {
        "tenure_months": tenure,
        "net_salary": net,
        "disposable_income": disposable_income,
        "existing_monthly_deductions": existing_monthly,
        "requested_amount": amount,
        "requested_period_months": int(requested_period_months),
        "employment_horizon_months": horizon,
        "advance_to_net_ratio": advance_to_net,
        "active_advance_count": active_advance_count,
        "employee_status": employee.status.value if employee.status else None,
        "department": employee.department,
        "job_role": employee.job_role,
    }

    policy_inputs = {f: _f(getattr(policy, f)) if _is_numeric(getattr(policy, f))
                     else getattr(policy, f)
                     for f in _POLICY_SNAPSHOT_FIELDS}
    policy_inputs["policy_version"] = policy.version

    updated = employee.updated_at.isoformat() if employee.updated_at else None
    provenance = {
        "employee": {"source": "employee_record", "last_updated_at": updated},
        "obligations": {"source": "computed", "count": active_advance_count},
        "policy": {"source": "policy_rules", "version": policy.version},
    }

    return FeatureBundle(
        feature_vector=feature_vector,
        derived_features=derived_features,
        policy_inputs=policy_inputs,
        provenance=provenance,
        reasons=reasons,
    )


def _is_active(obligation: FinancialObligation) -> bool:
    return obligation.status == ObligationStatus.ACTIVE


def _is_numeric(value: Any) -> bool:
    return isinstance(value, (int, float, decimal.Decimal)) and not isinstance(value, bool)


def _assert_no_monitor_fields(feature_vector: Dict[str, Any]) -> None:
    leaked = MONITOR_FIELDS & set(feature_vector.keys())
    if leaked:
        # A hard invariant: protected characteristics must never be model inputs.
        raise AssertionError("protected characteristics leaked into features: %s" % leaked)
