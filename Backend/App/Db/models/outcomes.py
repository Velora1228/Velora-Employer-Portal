"""M6 outcome domain: the append-only repayment cash ledger (and, in later
phases, delinquency projections and immutable outcome labels).

``RepaymentEvent`` is the source of truth for money movement on a disbursed
advance. The ``repayment_records`` schedule (status / amount_paid / paid_at) and
the ``financial_obligations`` balance are *derived projections* recomputed from
this ledger by ``settlement_service`` — never authored directly. Keeping the
ledger append-only (enforced by grant + trigger, the M1 pattern) preserves a
point-in-time-reconstructable financial trail: labels can be generated *as of*
any business date by replaying events up to that date.
"""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import DataSource, DelinquencyState, RepaymentEventType
from App.Db.base import Base, TenantScoped, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


class RepaymentEvent(UUIDPk, TenantScoped, Timestamps, Base):
    """One cash-ledger event against a disbursed advance.

    ``effective_date`` is the *business* date the money moved and is what
    point-in-time reconstruction keys on — deliberately distinct from
    ``created_at`` (when the row was recorded). A ``payment_reversed`` event
    carries ``reverses_event_id`` pointing at the payment it nullifies."""

    __tablename__ = "repayment_events"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # The installment this event targets; NULL means "allocate by waterfall"
    # (earliest unpaid first) or an advance-level event (e.g. write_off).
    repayment_record_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("repayment_records.id", ondelete="SET NULL")
    )
    event_type: Mapped[RepaymentEventType] = mapped_column(
        pg_enum(RepaymentEventType, "repayment_event_type"), nullable=False
    )
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    effective_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    reverses_event_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("repayment_events.id", ondelete="SET NULL")
    )
    source: Mapped[Optional[DataSource]] = mapped_column(pg_enum(DataSource, "data_source"))
    note: Mapped[Optional[str]] = mapped_column(Text)
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))


class AdvanceDelinquency(UUIDPk, TenantScoped, Timestamps, Base):
    """Current delinquency projection for one disbursed advance (one row per
    recommendation, upserted by ``delinquency_service.recompute``).

    ``days_past_due`` is the state *as of* the last recompute; ``worst_dpd`` and
    ``ever_defaulted`` are sticky, cadence-independent facts computed from the full
    schedule + ledger, so a loan that hit 90+ DPD and later cured is still recorded
    as having defaulted (what a repayment label needs)."""

    __tablename__ = "advance_delinquency"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"),
        nullable=False, unique=True, index=True,
    )
    as_of: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    days_past_due: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    worst_dpd: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    delinquency_state: Mapped[DelinquencyState] = mapped_column(
        pg_enum(DelinquencyState, "delinquency_state"), nullable=False
    )
    outstanding_amount: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    oldest_unpaid_due_date: Mapped[Optional[datetime.date]] = mapped_column(Date)
    missed_installments: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_payment_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ever_defaulted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    entered_default_at: Mapped[Optional[datetime.date]] = mapped_column(Date)
    settled_at: Mapped[Optional[datetime.date]] = mapped_column(Date)


class DelinquencyTransition(UUIDPk, TenantScoped, Timestamps, Base):
    """Append-only history of delinquency-state changes for one advance — the
    substrate for roll-rate matrices and an auditable delinquency trail. A row is
    written only when the state actually changes on a recompute."""

    __tablename__ = "delinquency_transitions"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    as_of: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    from_state: Mapped[Optional[DelinquencyState]] = mapped_column(
        pg_enum(DelinquencyState, "delinquency_state")
    )
    to_state: Mapped[DelinquencyState] = mapped_column(
        pg_enum(DelinquencyState, "delinquency_state"), nullable=False
    )
    days_past_due: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
