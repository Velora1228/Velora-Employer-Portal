"""Delinquency & default tracking — deterministic, as-of, idempotent.

``recompute(as_of)`` derives each disbursed advance's delinquency state from the
schedule + settlement ledger and upserts ``advance_delinquency``, appending a
``delinquency_transitions`` row only when the current bucket actually changes.

Two properties matter for downstream labels and analytics:

* **Cadence independence.** ``worst_dpd`` / ``ever_defaulted`` / ``first_payment
  _default`` are computed from how late each installment *was* settled (or how
  overdue it is at ``as_of``), not from a live snapshot — so a loan that reached
  90+ DPD and later cured is still recorded as having defaulted, regardless of how
  often recompute ran.
* **Determinism.** No wall-clock: the caller passes ``as_of``. Re-running with the
  same ``as_of`` yields the same projection and writes no new transition.

Time is owned here; cash is owned by ``settlement_service``. This module only
reads the schedule/ledger and writes delinquency rows.
"""
import dataclasses
import datetime
import decimal
import uuid
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.enums import (
    DelinquencyState,
    ObligationStatus,
    ObligationType,
    RepaymentEventType,
    RepaymentStatus,
)
from App.Core.errors import NotFoundError
from App.Db.models import (
    AdvanceDelinquency,
    DelinquencyTransition,
    FinancialObligation,
    RepaymentEvent,
    RepaymentRecord,
)

# Default-definition inputs. The label definition (Phase 3) is authoritative for
# *labels*; these drive the operational delinquency projection and agree with the
# seeded label definition by default.
DEFAULT_DPD_THRESHOLD = 90
FPD_WINDOW_DAYS = 30

_TERMINAL = (DelinquencyState.SETTLED, DelinquencyState.WRITTEN_OFF)


@dataclasses.dataclass
class RecomputeSummary:
    as_of: datetime.date
    evaluated: int
    transitioned: int


@dataclasses.dataclass
class _Metrics:
    days_past_due: int
    worst_dpd: int
    state: DelinquencyState
    outstanding_amount: Optional[decimal.Decimal]
    oldest_unpaid_due_date: Optional[datetime.date]
    missed_installments: int
    first_payment_default: bool
    ever_defaulted: bool
    entered_default_at: Optional[datetime.date]
    settled_at: Optional[datetime.date]


def _bucket(dpd: int) -> DelinquencyState:
    if dpd <= 0:
        return DelinquencyState.CURRENT
    if dpd < 30:
        return DelinquencyState.DPD_1_29
    if dpd < 60:
        return DelinquencyState.DPD_30_59
    if dpd < 90:
        return DelinquencyState.DPD_60_89
    return DelinquencyState.DPD_90_PLUS


def _installment_lateness(r: RepaymentRecord, as_of: datetime.date) -> int:
    """How late installment ``r`` is/was, in days (0 if paid on time, waived, or
    not yet due). Uses the settlement date for paid rows, ``as_of`` for open rows —
    this is the cadence-independent 'worst it ever got' contribution."""
    if r.status == RepaymentStatus.PAID and r.paid_at is not None:
        return max(0, (r.paid_at.date() - r.due_date).days)
    if r.status == RepaymentStatus.WAIVED:
        return 0  # forgiven, not a delinquency
    # scheduled / partially_paid / missed -> currently unpaid
    return max(0, (as_of - r.due_date).days) if as_of > r.due_date else 0


def _metrics(
    schedule: List[RepaymentRecord], events: List[RepaymentEvent],
    obligation: Optional[FinancialObligation], as_of: datetime.date, *,
    dpd_threshold: int,
) -> _Metrics:
    current_dpd = 0
    worst_dpd = 0
    missed = 0
    oldest_unpaid: Optional[datetime.date] = None
    entered_default_at: Optional[datetime.date] = None
    fpd = False

    for r in schedule:
        late = _installment_lateness(r, as_of)
        worst_dpd = max(worst_dpd, late)
        if late >= dpd_threshold:
            crossed = r.due_date + datetime.timedelta(days=dpd_threshold)
            entered_default_at = min(entered_default_at or crossed, crossed)
        if r.installment_number == 1 and late >= FPD_WINDOW_DAYS:
            fpd = True
        open_row = r.status in (
            RepaymentStatus.SCHEDULED, RepaymentStatus.PARTIALLY_PAID,
            RepaymentStatus.MISSED,
        )
        if open_row and as_of > r.due_date:
            missed += 1
            current_dpd = max(current_dpd, (as_of - r.due_date).days)
            oldest_unpaid = min(oldest_unpaid or r.due_date, r.due_date)

    written_off = any(e.event_type == RepaymentEventType.WRITE_OFF for e in events)
    outstanding = (
        decimal.Decimal(str(obligation.outstanding_balance))
        if obligation is not None and obligation.outstanding_balance is not None
        else None
    )
    settled_at: Optional[datetime.date] = None
    if written_off:
        state = DelinquencyState.WRITTEN_OFF
    elif obligation is not None and obligation.status == ObligationStatus.CLOSED:
        state = DelinquencyState.SETTLED
        paid_dates = [r.paid_at.date() for r in schedule if r.paid_at is not None]
        settled_at = max(paid_dates) if paid_dates else as_of
    else:
        state = _bucket(current_dpd)

    return _Metrics(
        days_past_due=current_dpd, worst_dpd=worst_dpd, state=state,
        outstanding_amount=outstanding, oldest_unpaid_due_date=oldest_unpaid,
        missed_installments=missed, first_payment_default=fpd,
        ever_defaulted=worst_dpd >= dpd_threshold, entered_default_at=entered_default_at,
        settled_at=settled_at,
    )


def _disbursed_advances(
    db: Session, company_id: Optional[uuid.UUID], recommendation_id: Optional[uuid.UUID],
) -> List[FinancialObligation]:
    """The prior-advance obligations in scope — one per disbursed advance."""
    stmt = select(FinancialObligation).where(
        FinancialObligation.obligation_type == ObligationType.PRIOR_ADVANCE)
    if company_id is not None:
        stmt = stmt.where(FinancialObligation.company_id == company_id)
    if recommendation_id is not None:
        stmt = stmt.where(FinancialObligation.source_recommendation_id == recommendation_id)
    return list(db.execute(stmt).scalars().all())


def recompute(
    db: Session, as_of: datetime.date, *,
    company_id: Optional[uuid.UUID] = None,
    recommendation_id: Optional[uuid.UUID] = None,
    dpd_threshold: int = DEFAULT_DPD_THRESHOLD,
) -> RecomputeSummary:
    """Recompute delinquency for all disbursed advances in scope as of ``as_of``.

    Idempotent: a repeated call with the same ``as_of`` produces the same rows and
    appends no new transition. Already-terminal advances are skipped."""
    obligations = _disbursed_advances(db, company_id, recommendation_id)
    existing = _existing_by_rec(db, [o.source_recommendation_id for o in obligations])

    evaluated = 0
    transitioned = 0
    for ob in obligations:
        rec_id = ob.source_recommendation_id
        if rec_id is None:
            continue
        prior = existing.get(rec_id)
        if prior is not None and prior.delinquency_state in _TERMINAL:
            continue  # terminal state is stable; nothing to recompute

        schedule = list(db.execute(
            select(RepaymentRecord).where(RepaymentRecord.recommendation_id == rec_id)
            .order_by(RepaymentRecord.installment_number)).scalars().all())
        if not schedule:
            continue
        events = list(db.execute(
            select(RepaymentEvent).where(RepaymentEvent.recommendation_id == rec_id)
        ).scalars().all())

        m = _metrics(schedule, events, ob, as_of, dpd_threshold=dpd_threshold)
        _mark_missed(schedule, as_of)
        evaluated += 1
        if _apply(db, ob, rec_id, prior, m, as_of):
            transitioned += 1

    db.flush()
    return RecomputeSummary(as_of=as_of, evaluated=evaluated, transitioned=transitioned)


def _mark_missed(schedule: List[RepaymentRecord], as_of: datetime.date) -> None:
    """Stamp genuinely past-due, still-unpaid installments ``missed`` — the
    time-driven half of the schedule projection (settlement owns the cash half and
    preserves this mark). Idempotent."""
    for r in schedule:
        if r.status == RepaymentStatus.SCHEDULED and as_of > r.due_date:
            r.status = RepaymentStatus.MISSED


def _apply(db, ob, rec_id, prior: Optional[AdvanceDelinquency], m: _Metrics,
           as_of: datetime.date) -> bool:
    """Upsert the projection; append a transition iff the bucket changed. Returns
    whether a transition was written."""
    from_state = prior.delinquency_state if prior is not None else None
    changed = from_state != m.state
    if prior is None:
        prior = AdvanceDelinquency(company_id=ob.company_id, recommendation_id=rec_id)
        db.add(prior)
    prior.as_of = as_of
    prior.days_past_due = m.days_past_due
    prior.worst_dpd = m.worst_dpd
    prior.delinquency_state = m.state
    prior.outstanding_amount = m.outstanding_amount
    prior.oldest_unpaid_due_date = m.oldest_unpaid_due_date
    prior.missed_installments = m.missed_installments
    prior.first_payment_default = m.first_payment_default
    prior.ever_defaulted = m.ever_defaulted
    prior.entered_default_at = m.entered_default_at
    prior.settled_at = m.settled_at

    if changed:
        db.add(DelinquencyTransition(
            company_id=ob.company_id, recommendation_id=rec_id, as_of=as_of,
            from_state=from_state, to_state=m.state, days_past_due=m.days_past_due,
        ))
    return changed


def _existing_by_rec(db, rec_ids) -> Dict[uuid.UUID, AdvanceDelinquency]:
    ids = [r for r in rec_ids if r is not None]
    if not ids:
        return {}
    rows = db.execute(
        select(AdvanceDelinquency).where(AdvanceDelinquency.recommendation_id.in_(ids))
    ).scalars().all()
    return {r.recommendation_id: r for r in rows}


def state_for(db: Session, recommendation_id: uuid.UUID) -> AdvanceDelinquency:
    row = db.execute(
        select(AdvanceDelinquency).where(
            AdvanceDelinquency.recommendation_id == recommendation_id)
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("no delinquency record; run a recompute first")
    return row
