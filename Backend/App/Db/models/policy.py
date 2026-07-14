"""Versioned company policy rules — never mutated in place."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import (
    Boolean,
    Integer,
    Numeric,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Db.base import Base, TenantScoped, Timestamps, UUIDPk


class PolicyRules(UUIDPk, TenantScoped, Timestamps, Base):
    """One immutable row per (company, version). A recommendation always
    references the version active at decision time.

    Risk-classification thresholds and approval config are stored as JSON here
    (not hardcoded) so tuning is a config change, not a deploy (review item)."""

    __tablename__ = "policy_rules"
    __table_args__ = (
        UniqueConstraint("company_id", "version", name="company_version"),
    )

    version: Mapped[int] = mapped_column(Integer, nullable=False)
    max_advance_amount: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    max_advance_pct_of_salary: Mapped[Optional[float]] = mapped_column(Numeric(5, 4))
    min_tenure_months: Mapped[Optional[int]] = mapped_column(Integer)
    max_repayment_period_months: Mapped[Optional[int]] = mapped_column(Integer)
    max_deduction_pct_of_disposable_income: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 4)
    )
    max_concurrent_advances: Mapped[Optional[int]] = mapped_column(Integer)
    department_restrictions_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    role_restrictions_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    approval_hierarchy_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    manual_override_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    # Config-not-code additions:
    risk_classification_thresholds_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    approval_config_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    effective_from: Mapped[datetime.datetime] = mapped_column(nullable=False)
    effective_to: Mapped[Optional[datetime.datetime]] = mapped_column()
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
