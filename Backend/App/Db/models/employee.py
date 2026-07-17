"""Employee profile, protected-attribute vault, and history events."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import (
    DataSource,
    EmployeeStatus,
    EmploymentEventType,
    EmploymentType,
)
from App.Db.base import Base, TenantScoped, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


class Employee(UUIDPk, TenantScoped, Timestamps, Base):
    __tablename__ = "employees"
    __table_args__ = (
        # M3: idempotent CSV upsert keys on (tenant, external id); also the
        # natural business key for an employee within a company.
        UniqueConstraint(
            "company_id", "employee_external_id", name="uq_employees_company_external_id"
        ),
    )

    employee_external_id: Mapped[str] = mapped_column(String(120), nullable=False)
    date_of_joining: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    employment_type: Mapped[EmploymentType] = mapped_column(
        pg_enum(EmploymentType, "employment_type"), nullable=False
    )
    # M3 lifecycle state (soft states; never hard deleted).
    status: Mapped[EmployeeStatus] = mapped_column(
        pg_enum(EmployeeStatus, "employee_status"),
        nullable=False,
        server_default=text("'active'"),
    )
    job_role: Mapped[Optional[str]] = mapped_column(String(120))
    department: Mapped[Optional[str]] = mapped_column(String(120))
    work_location: Mapped[Optional[str]] = mapped_column(String(120))
    # Employment-horizon fields (data-spec §2 additions) — the core failure mode:
    contract_end_date: Mapped[Optional[datetime.date]] = mapped_column(Date)
    probation_status: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    notice_flag: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    resignation_date: Mapped[Optional[datetime.date]] = mapped_column(Date)
    # Compensation (current values; point-in-time copies are frozen per
    # recommendation in recommendation_features, so history loss here does not
    # break audit reproducibility).
    gross_salary: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    net_salary: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    fixed_variable_split: Mapped[Optional[dict]] = mapped_column(JSONB)
    current_status: Mapped[Optional[str]] = mapped_column(String(60))


class EmployeeMonitorAttributes(UUIDPk, TenantScoped, Timestamps, Base):
    """Protected characteristics — [MONITOR] only.

    Structurally quarantined: a dedicated table with its own extra-restrictive
    RLS policy (readable only under app.access_context='bias_audit' or by
    compliance/super_admin). Recommendation and ML code paths are physically
    denied these rows. NEVER a model input."""

    __tablename__ = "employee_monitor_attributes"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    age_band: Mapped[Optional[str]] = mapped_column(String(40))
    gender: Mapped[Optional[str]] = mapped_column(String(40))
    marital_status: Mapped[Optional[str]] = mapped_column(String(40))
    dependents_count: Mapped[Optional[int]] = mapped_column()
    education_level: Mapped[Optional[str]] = mapped_column(String(80))
    source: Mapped[Optional[DataSource]] = mapped_column(pg_enum(DataSource, "data_source"))


class EmploymentHistoryEvent(UUIDPk, TenantScoped, Timestamps, Base):
    __tablename__ = "employment_history_events"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[EmploymentEventType] = mapped_column(
        pg_enum(EmploymentEventType, "employment_event_type"), nullable=False
    )
    event_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    details_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    source: Mapped[Optional[DataSource]] = mapped_column(pg_enum(DataSource, "data_source"))
