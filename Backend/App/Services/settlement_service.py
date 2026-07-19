"""Settlement: turn the append-only repayment ledger into truth.

The ledger (``repayment_events``) is authoritative; the schedule
(``repayment_records``) and the obligation balance (``financial_obligations``)
are *derived projections* recomputed here from the full event history. Every
mutation path (post / reverse / waive / write-off) appends one immutable event
then calls :func:`_reproject`, which is a pure function of the ledger — so the
projection is deterministic, idempotent, and always reconstructable.

This module also closes the M4 affordability loop: once an advance is fully
repaid (or written off) its obligation flips to ``closed``, so
``feature_service`` stops counting it against a repeat borrower's capacity and
concurrent-advance limit. Before M6, obligations were created ``active`` and
never settled — a latent correctness bug this phase fixes.

Allocation is deterministic: a payment/​waiver targeting a specific installment
applies there first, then waterfalls to the earliest unpaid installment; a
``payment_reversed`` event nullifies the payment it references. ``effective_date``
(the business date the money moved) — not ``created_at`` — is what point-in-time
label generation replays against.
"""
import datetime
import decimal
import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import (
    AuditAction,
    DataSource,
    ObligationStatus,
    ObligationType,
    RepaymentEventType,
    RepaymentStatus,
)
from App.Core.errors import ConflictError, NotFoundError, ValidationError
from App.Db.models import (
    FinancialObligation,
    Recommendation,
    RepaymentEvent,
    RepaymentRecord,
)
from App.Services import audit_service

_CENTS = decimal.Decimal("0.01")
_ZERO = decimal.Decimal("0")


def _money(value) -> decimal.Decimal:
    return decimal.Decimal(str(value or 0)).quantize(_CENTS, rounding=decimal.ROUND_HALF_UP)


def _today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def _as_dt(d: datetime.date) -> datetime.datetime:
    return datetime.datetime.combine(d, datetime.time.min, tzinfo=datetime.timezone.utc)


# ---- loading ----------------------------------------------------------------
def _load_advance(db: Session, recommendation_id: uuid.UUID):
    """Load the recommendation, its ordered schedule, and its obligation. Raises
    if the recommendation is unknown or was never disbursed (no schedule)."""
    rec = db.execute(
        select(Recommendation).where(Recommendation.id == recommendation_id)
    ).scalar_one_or_none()
    if rec is None:
        raise NotFoundError("advance not found")
    schedule = list(db.execute(
        select(RepaymentRecord)
        .where(RepaymentRecord.recommendation_id == rec.id)
        .order_by(RepaymentRecord.installment_number)
    ).scalars().all())
    if not schedule:
        raise ValidationError("this recommendation has no disbursed advance to settle")
    obligation = db.execute(
        select(FinancialObligation).where(
            FinancialObligation.source_recommendation_id == rec.id,
            FinancialObligation.obligation_type == ObligationType.PRIOR_ADVANCE,
        )
    ).scalars().first()
    return rec, schedule, obligation


def _events(db: Session, recommendation_id: uuid.UUID) -> List[RepaymentEvent]:
    """Ledger in deterministic replay order: business date, then insert order."""
    return list(db.execute(
        select(RepaymentEvent)
        .where(RepaymentEvent.recommendation_id == recommendation_id)
        .order_by(
            RepaymentEvent.effective_date,
            RepaymentEvent.created_at,
            RepaymentEvent.id,
        )
    ).scalars().all())


# ---- projection -------------------------------------------------------------
def _apply(schedule, acc, paid_at, event, amount, *, record_paid_at) -> None:
    """Allocate ``amount`` into per-installment accumulator ``acc``: targeted
    installment first (if any), then earliest-unpaid waterfall. Overpayment
    beyond the schedule total is ignored."""
    order = []
    if event.repayment_record_id is not None:
        order = [r for r in schedule if r.id == event.repayment_record_id]
    order += [r for r in schedule if r not in order]

    remaining = amount
    for r in order:
        if remaining <= 0:
            break
        due = _money(r.amount_due)
        room = due - acc[r.id]
        if room <= 0:
            continue
        applied = min(room, remaining)
        acc[r.id] += applied
        remaining -= applied
        if record_paid_at and acc[r.id] >= due:
            paid_at[r.id] = _as_dt(event.effective_date)


def _reproject(db: Session, rec: Recommendation) -> None:
    """Recompute schedule statuses and the obligation balance from the ledger.
    Pure and idempotent: derived entirely from the events, never incremental."""
    schedule = list(db.execute(
        select(RepaymentRecord)
        .where(RepaymentRecord.recommendation_id == rec.id)
        .order_by(RepaymentRecord.installment_number)
    ).scalars().all())
    events = _events(db, rec.id)

    reversed_ids = {
        e.reverses_event_id for e in events
        if e.event_type == RepaymentEventType.PAYMENT_REVERSED and e.reverses_event_id
    }
    paid = {r.id: _ZERO for r in schedule}
    waived = {r.id: _ZERO for r in schedule}
    paid_at = {r.id: None for r in schedule}
    write_off_total = _ZERO

    for e in events:
        if e.event_type == RepaymentEventType.PAYMENT_POSTED:
            if e.id in reversed_ids:
                continue  # nullified by a reversal
            _apply(schedule, paid, paid_at, e, _money(e.amount), record_paid_at=True)
        elif e.event_type == RepaymentEventType.WAIVER:
            _apply(schedule, waived, paid_at, e, _money(e.amount), record_paid_at=False)
        elif e.event_type == RepaymentEventType.WRITE_OFF:
            write_off_total += _money(e.amount)

    for r in schedule:
        p, w, due = paid[r.id], waived[r.id], _money(r.amount_due)
        r.amount_paid = p
        if p >= due:
            r.status = RepaymentStatus.PAID
            r.paid_at = paid_at[r.id]
        elif w > 0 and (p + w) >= due:
            r.status = RepaymentStatus.WAIVED
            r.paid_at = paid_at[r.id]
        elif p > 0:
            r.status = RepaymentStatus.PARTIALLY_PAID
            r.paid_at = None
        else:
            # Uncovered: cash view is 'scheduled'. Preserve a 'missed' mark set by
            # the (time-driven) delinquency recompute — P1 owns cash, P2 owns time.
            if r.status != RepaymentStatus.MISSED:
                r.status = RepaymentStatus.SCHEDULED
            r.paid_at = None

    obligation = db.execute(
        select(FinancialObligation).where(
            FinancialObligation.source_recommendation_id == rec.id,
            FinancialObligation.obligation_type == ObligationType.PRIOR_ADVANCE,
        )
    ).scalars().first()
    if obligation is not None:
        principal = sum((_money(r.amount_due) for r in schedule), _ZERO)
        settled = sum(paid.values(), _ZERO) + sum(waived.values(), _ZERO) + write_off_total
        outstanding = max(_ZERO, principal - settled)
        obligation.outstanding_balance = outstanding
        obligation.status = (
            ObligationStatus.CLOSED
            if write_off_total > 0 or outstanding <= 0
            else ObligationStatus.ACTIVE
        )
    db.flush()


# ---- public operations ------------------------------------------------------
def _append_event(
    db: Session, rec: Recommendation, principal: Principal, *,
    event_type: RepaymentEventType, amount: decimal.Decimal,
    effective_date: datetime.date, repayment_record_id: Optional[uuid.UUID] = None,
    reverses_event_id: Optional[uuid.UUID] = None,
    source: Optional[DataSource] = None, note: Optional[str] = None,
) -> RepaymentEvent:
    event = RepaymentEvent(
        company_id=rec.company_id, recommendation_id=rec.id,
        repayment_record_id=repayment_record_id, event_type=event_type,
        amount=amount, effective_date=effective_date,
        reverses_event_id=reverses_event_id, source=source, note=note,
        actor_user_id=principal.user_id,
    )
    db.add(event)
    db.flush()
    return event


def _audit(db, rec, principal, event, action=AuditAction.UPDATE) -> None:
    audit_service.record_event(
        db, company_id=rec.company_id, actor_user_id=principal.user_id,
        action=action, entity_type="repayment_event", entity_id=event.id,
        detail={"event": event.event_type.value, "recommendation_id": str(rec.id),
                "amount": str(event.amount), "effective_date": str(event.effective_date)},
    )


def post_payment(
    db: Session, principal: Principal, recommendation_id: uuid.UUID, *,
    amount, effective_date: Optional[datetime.date] = None,
    installment_number: Optional[int] = None,
    source: Optional[DataSource] = None, note: Optional[str] = None,
) -> RepaymentEvent:
    """Record a repayment against an advance and re-project the schedule/obligation."""
    rec, schedule, obligation = _load_advance(db, recommendation_id)
    amt = _money(amount)
    if amt <= 0:
        raise ValidationError("payment amount must be greater than 0",
                              details={"fields": {"amount": "must be > 0"}})
    record_id = _resolve_installment(schedule, installment_number)
    event = _append_event(
        db, rec, principal, event_type=RepaymentEventType.PAYMENT_POSTED,
        amount=amt, effective_date=effective_date or _today(),
        repayment_record_id=record_id, source=source or DataSource.PAYROLL, note=note,
    )
    _reproject(db, rec)
    _audit(db, rec, principal, event)
    return event


def reverse_payment(
    db: Session, principal: Principal, event_id: uuid.UUID, reason: str,
) -> RepaymentEvent:
    """Nullify a previously posted payment (e.g. a bounced payroll deduction)."""
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("a reason is required to reverse a payment")
    original = db.execute(
        select(RepaymentEvent).where(RepaymentEvent.id == event_id)
    ).scalar_one_or_none()
    if original is None:
        raise NotFoundError("payment event not found")
    if original.event_type != RepaymentEventType.PAYMENT_POSTED:
        raise ValidationError("only a posted payment can be reversed")
    already = db.execute(
        select(RepaymentEvent).where(RepaymentEvent.reverses_event_id == original.id)
    ).scalars().first()
    if already is not None:
        raise ConflictError("this payment has already been reversed")

    rec, _, _ = _load_advance(db, original.recommendation_id)
    event = _append_event(
        db, rec, principal, event_type=RepaymentEventType.PAYMENT_REVERSED,
        amount=_money(original.amount), effective_date=_today(),
        repayment_record_id=original.repayment_record_id,
        reverses_event_id=original.id, note=reason,
    )
    _reproject(db, rec)
    _audit(db, rec, principal, event)
    return event


def waive(
    db: Session, principal: Principal, recommendation_id: uuid.UUID, *,
    amount=None, installment_number: Optional[int] = None, reason: str,
) -> RepaymentEvent:
    """Forgive owed amount (a loss decision). Either name an installment (its
    remaining balance is waived) or pass an explicit amount."""
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("a reason is required to waive")
    rec, schedule, _ = _load_advance(db, recommendation_id)

    record_id = _resolve_installment(schedule, installment_number)
    if amount is not None:
        amt = _money(amount)
    elif record_id is not None:
        row = next(r for r in schedule if r.id == record_id)
        amt = max(_ZERO, _money(row.amount_due) - _money(row.amount_paid))
    else:
        raise ValidationError("waive requires an amount or an installment_number")
    if amt <= 0:
        raise ValidationError("waiver amount must be greater than 0")

    event = _append_event(
        db, rec, principal, event_type=RepaymentEventType.WAIVER,
        amount=amt, effective_date=_today(), repayment_record_id=record_id, note=reason,
    )
    _reproject(db, rec)
    _audit(db, rec, principal, event)
    return event


def write_off(
    db: Session, principal: Principal, recommendation_id: uuid.UUID, *, reason: str,
) -> RepaymentEvent:
    """Terminally write off the remaining outstanding balance (closes the advance)."""
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("a reason is required to write off")
    rec, _, obligation = _load_advance(db, recommendation_id)
    if obligation is None:
        raise ValidationError("no obligation to write off")
    outstanding = _money(obligation.outstanding_balance)
    if outstanding <= 0:
        raise ConflictError("nothing outstanding to write off")

    event = _append_event(
        db, rec, principal, event_type=RepaymentEventType.WRITE_OFF,
        amount=outstanding, effective_date=_today(), note=reason,
    )
    _reproject(db, rec)
    _audit(db, rec, principal, event)
    return event


# ---- reads ------------------------------------------------------------------
def get_schedule(db: Session, recommendation_id: uuid.UUID) -> List[RepaymentRecord]:
    _load_advance(db, recommendation_id)  # existence/ownership gate
    return list(db.execute(
        select(RepaymentRecord)
        .where(RepaymentRecord.recommendation_id == recommendation_id)
        .order_by(RepaymentRecord.installment_number)
    ).scalars().all())


def ledger(db: Session, recommendation_id: uuid.UUID) -> List[RepaymentEvent]:
    _load_advance(db, recommendation_id)  # existence/ownership gate
    return _events(db, recommendation_id)


def _resolve_installment(schedule, installment_number) -> Optional[uuid.UUID]:
    if installment_number is None:
        return None
    match = next((r for r in schedule if r.installment_number == int(installment_number)), None)
    if match is None:
        raise ValidationError("installment %s does not exist on this advance"
                              % installment_number)
    return match.id
