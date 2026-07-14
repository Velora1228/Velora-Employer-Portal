"""Advance requests, recommendations, the decision-time feature snapshot, and
repayment schedules."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import (
    ApprovalRecommendation,
    EligibilityResult,
    HumanDecision,
    RepaymentStatus,
    RequestStatus,
    RiskClassification,
)
from App.Db.base import Base, TenantScoped, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


class SalaryAdvanceRequest(UUIDPk, TenantScoped, Timestamps, Base):
    __tablename__ = "salary_advance_requests"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    requested_period_months: Mapped[int] = mapped_column(Integer, nullable=False)
    purpose: Mapped[Optional[str]] = mapped_column(String(255))
    urgency: Mapped[Optional[str]] = mapped_column(String(40))
    preferred_schedule_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[RequestStatus] = mapped_column(
        pg_enum(RequestStatus, "request_status"), nullable=False
    )


class Recommendation(UUIDPk, TenantScoped, Timestamps, Base):
    """The engine's output for one request. Columns are ordered to make the
    corrected engine sequence auditable: requested period, then the
    horizon-capped period, then the affordability cap computed on the final
    period (horizon-before-affordability decision)."""

    __tablename__ = "recommendations"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("salary_advance_requests.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    model_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False
    )
    policy_rules_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("policy_rules.id", ondelete="RESTRICT"), nullable=False
    )

    # ML outputs
    probability_of_repayment: Mapped[Optional[float]] = mapped_column(Numeric(5, 4))
    risk_score: Mapped[Optional[float]] = mapped_column(Numeric(6, 4))
    risk_classification: Mapped[Optional[RiskClassification]] = mapped_column(
        pg_enum(RiskClassification, "risk_classification")
    )
    confidence_level: Mapped[Optional[float]] = mapped_column(Numeric(5, 4))

    # Engine sequence (horizon -> affordability -> amount)
    requested_period_months: Mapped[Optional[int]] = mapped_column(Integer)
    horizon_capped_period_months: Mapped[Optional[int]] = mapped_column(Integer)
    affordability_cap_amount: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    recommended_amount: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    recommended_period_months: Mapped[Optional[int]] = mapped_column(Integer)
    recommended_schedule_json: Mapped[Optional[dict]] = mapped_column(JSONB)

    approval_recommendation: Mapped[Optional[ApprovalRecommendation]] = mapped_column(
        pg_enum(ApprovalRecommendation, "approval_recommendation")
    )
    eligibility_result: Mapped[Optional[EligibilityResult]] = mapped_column(
        pg_enum(EligibilityResult, "eligibility_result")
    )
    not_eligible_reasons_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    explanation_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[RequestStatus] = mapped_column(
        pg_enum(RequestStatus, "request_status"), nullable=False
    )

    # Human decision (labels captured in M6)
    human_decision: Mapped[Optional[HumanDecision]] = mapped_column(
        pg_enum(HumanDecision, "human_decision")
    )
    human_decision_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    human_decision_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    override_flag: Mapped[Optional[bool]] = mapped_column()
    decision_reason: Mapped[Optional[str]] = mapped_column(Text)
    final_amount: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    final_period_months: Mapped[Optional[int]] = mapped_column(Integer)


class RecommendationFeatures(UUIDPk, TenantScoped, Timestamps, Base):
    """Frozen decision-time snapshot (M1 decision).

    Stores the exact model-input vector, derived ratios, policy inputs, and
    per-field provenance/freshness used for one recommendation. This is what
    makes any past decision reproducible and lets us later detect train/serve
    skew by recomputing from raw and diffing against this record."""

    __tablename__ = "recommendation_features"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("salary_advance_requests.id", ondelete="CASCADE"), nullable=False
    )
    feature_vector: Mapped[dict] = mapped_column(JSONB, nullable=False)
    derived_features: Mapped[Optional[dict]] = mapped_column(JSONB)
    policy_inputs: Mapped[Optional[dict]] = mapped_column(JSONB)
    # per-field {source, last_updated_at} — data-spec §13 provenance/freshness:
    provenance: Mapped[Optional[dict]] = mapped_column(JSONB)
    feature_lib_version: Mapped[Optional[str]] = mapped_column(String(60))
    # Records that the [MONITOR]-exclusion assertion passed at scoring time:
    monitor_excluded_asserted: Mapped[Optional[bool]] = mapped_column()


class RepaymentRecord(UUIDPk, TenantScoped, Timestamps, Base):
    __tablename__ = "repayment_records"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    installment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    amount_due: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    amount_paid: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    paid_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    status: Mapped[RepaymentStatus] = mapped_column(
        pg_enum(RepaymentStatus, "repayment_status"), nullable=False
    )
