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

from sqlalchemy import Date, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import DataSource, RepaymentEventType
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
