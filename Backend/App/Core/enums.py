"""Canonical enumerations.

Each of these maps 1:1 to a PostgreSQL ENUM type created in migration 0001.
The ``.value`` strings ARE the on-disk labels; SQLAlchemy columns are configured
with ``values_callable`` so the value (not the Python member name) is stored.
Do not reorder or rename members without a migration — PG enum labels are
append-only in practice.
"""
from enum import Enum


class UserRole(str, Enum):
    EMPLOYEE = "employee"
    HR_MANAGER = "hr_manager"
    FINANCE_OFFICER = "finance_officer"
    COMPANY_ADMIN = "company_admin"
    COMPLIANCE_OFFICER = "compliance_officer"  # M1 decision: distinct role
    SUPER_ADMIN = "super_admin"


class EmploymentType(str, Enum):
    FULL_TIME = "full_time"
    CONTRACT = "contract"
    PART_TIME = "part_time"


class EmployeeStatus(str, Enum):
    """Employee lifecycle state (M3). ``active`` employees are eligible for
    advances; ``inactive``/``archived`` are excluded but retained (never hard
    deleted) because requests/recommendations reference them and audit integrity
    depends on their survival. Added in migration 0006 (not 0001)."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


class RequestStatus(str, Enum):
    PENDING_ASSESSMENT = "pending_assessment"
    READY_FOR_REVIEW = "ready_for_review"
    APPROVED = "approved"
    MODIFIED_APPROVED = "modified_approved"
    REJECTED = "rejected"
    NOT_ELIGIBLE = "not_eligible"
    WITHDRAWN = "withdrawn"


class RiskClassification(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


class ApprovalRecommendation(str, Enum):
    RECOMMEND_APPROVE = "recommend_approve"
    RECOMMEND_APPROVE_WITH_MODIFICATION = "recommend_approve_with_modification"
    RECOMMEND_MANUAL_REVIEW = "recommend_manual_review"
    RECOMMEND_DECLINE = "recommend_decline"


class EligibilityResult(str, Enum):
    ELIGIBLE = "eligible"
    NOT_ELIGIBLE = "not_eligible"


class HumanDecision(str, Enum):
    APPROVED = "approved"
    MODIFIED = "modified"
    REJECTED = "rejected"


class ObligationType(str, Enum):
    PRIOR_ADVANCE = "prior_advance"
    EMI = "emi"
    COMPANY_LOAN = "company_loan"


class ObligationStatus(str, Enum):
    ACTIVE = "active"
    CLOSED = "closed"


class ConsentType(str, Enum):
    BANKING = "banking"
    CREDIT_BUREAU = "credit_bureau"


class RepaymentStatus(str, Enum):
    SCHEDULED = "scheduled"
    PAID = "paid"
    PARTIALLY_PAID = "partially_paid"
    MISSED = "missed"
    WAIVED = "waived"


class RepaymentEventType(str, Enum):
    """Append-only cash-ledger event kinds (M6). The ledger is the source of
    truth; ``repayment_records`` status/amount_paid are a derived projection of
    these events. Added in migration 0009."""

    PAYMENT_POSTED = "payment_posted"
    PAYMENT_REVERSED = "payment_reversed"    # nullifies a prior payment (reverses_event_id)
    WAIVER = "waiver"                        # employer forgives owed amount
    WRITE_OFF = "write_off"                  # terminal loss; closes the advance


class DelinquencyState(str, Enum):
    """Current delinquency bucket of a disbursed advance, derived deterministically
    from the schedule + ledger at an ``as_of`` date. ``settled``/``written_off``
    are terminal. "Default" is tracked separately as the sticky ``ever_defaulted``
    flag (worst-ever DPD ≥ threshold), which is cadence-independent even if a loan
    later cures. Added in migration 0010."""

    CURRENT = "current"
    DPD_1_29 = "dpd_1_29"
    DPD_30_59 = "dpd_30_59"
    DPD_60_89 = "dpd_60_89"
    DPD_90_PLUS = "dpd_90_plus"
    SETTLED = "settled"
    WRITTEN_OFF = "written_off"


class LabelOutcome(str, Enum):
    """The supervised target for a funded advance (M6). ``censored`` = not yet
    mature (outcome unknown, excluded from training); ``indeterminate`` = mature
    but not cleanly good/bad. Added in migration 0011."""

    GOOD = "good"
    BAD = "bad"
    INDETERMINATE = "indeterminate"
    CENSORED = "censored"


class ModelStatus(str, Enum):
    SHADOW = "shadow"
    ACTIVE = "active"
    RETIRED = "retired"


class ModelKind(str, Enum):
    HEURISTIC = "heuristic"                    # M1 decision: v0 baseline behind /score
    TRAINED_GLOBAL = "trained_global"
    TRAINED_CALIBRATED = "trained_calibrated"


class EmploymentEventType(str, Enum):
    PROMOTION = "promotion"
    ROLE_CHANGE = "role_change"
    DISCIPLINARY = "disciplinary"
    LEAVE = "leave"


class DataSource(str, Enum):
    PAYROLL = "payroll"
    HRIS = "hris"
    SELF_REPORTED = "self_reported"
    BANK = "bank"
    BUREAU = "bureau"
    COMPUTED = "computed"


class AuditAction(str, Enum):
    CREATE = "create"
    UPDATE = "update"
    DECISION = "decision"
    OVERRIDE = "override"
    ACCESS = "access"
    LOGIN = "login"
    POLICY_CHANGE = "policy_change"
    INGEST = "ingest"
    MODEL_CHANGE = "model_change"  # M5: model registry lifecycle (added in migration 0007)


# Convenience: every PG enum type name -> the Python enum, used by migration 0001.
PG_ENUMS = {
    "user_role": UserRole,
    "employment_type": EmploymentType,
    "employee_status": EmployeeStatus,
    "request_status": RequestStatus,
    "risk_classification": RiskClassification,
    "approval_recommendation": ApprovalRecommendation,
    "eligibility_result": EligibilityResult,
    "human_decision": HumanDecision,
    "obligation_type": ObligationType,
    "obligation_status": ObligationStatus,
    "consent_type": ConsentType,
    "repayment_status": RepaymentStatus,
    "repayment_event_type": RepaymentEventType,
    "delinquency_state": DelinquencyState,
    "label_outcome": LabelOutcome,
    "model_status": ModelStatus,
    "model_kind": ModelKind,
    "employment_event_type": EmploymentEventType,
    "data_source": DataSource,
    "audit_action": AuditAction,
}
