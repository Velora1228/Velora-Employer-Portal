"""Existing financial obligations and consent records."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import ConsentType, DataSource, ObligationStatus, ObligationType
from App.Db.base import Base, TenantScoped, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


class FinancialObligation(UUIDPk, TenantScoped, Timestamps, Base):
    """Active/closed deductions the employee already carries.

    ``source_recommendation_id`` wires an approved Velora advance back to the
    obligation it creates, so the next request's affordability check can see
    in-flight advances (closes review item H)."""

    __tablename__ = "financial_obligations"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    obligation_type: Mapped[ObligationType] = mapped_column(
        pg_enum(ObligationType, "obligation_type"), nullable=False
    )
    source_recommendation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("recommendations.id", ondelete="SET NULL")
    )
    outstanding_balance: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    monthly_deduction: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    status: Mapped[ObligationStatus] = mapped_column(
        pg_enum(ObligationStatus, "obligation_status"), nullable=False
    )


class ConsentRecord(UUIDPk, TenantScoped, Timestamps, Base):
    """Gates banking (§6) and credit-bureau (§7) data at the query level."""

    __tablename__ = "consent_records"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    consent_type: Mapped[ConsentType] = mapped_column(
        pg_enum(ConsentType, "consent_type"), nullable=False
    )
    granted_at: Mapped[datetime.datetime] = mapped_column(nullable=False)
    expires_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    revoked_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    legal_basis_note: Mapped[Optional[str]] = mapped_column(Text)
    source: Mapped[Optional[DataSource]] = mapped_column(pg_enum(DataSource, "data_source"))
