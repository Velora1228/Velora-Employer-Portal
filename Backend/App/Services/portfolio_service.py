"""Employer portfolio intelligence — tenant-scoped, monitor-excluded, read-only.

Every function runs inside the caller's RLS-confined session, so it sees exactly
one tenant's book and nothing else. None of it touches
``employee_monitor_attributes`` (protected characteristics): portfolio analytics
are computed only from advances, schedules, the settlement ledger, and the
delinquency projection — a structural guarantee, asserted by test. Delinquency
figures reflect the last ``delinquency_service.recompute``; exposure/disbursement
are read live.

Computation is on-demand (correctness first); a materialized snapshot is a later
scale optimization behind this same boundary.
"""
import collections
import datetime
import decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.enums import (
    DelinquencyState,
    HumanDecision,
    ObligationStatus,
    ObligationType,
    RepaymentStatus,
)
from App.Db.models import (
    AdvanceDelinquency,
    DelinquencyTransition,
    Employee,
    FinancialObligation,
    Recommendation,
    RepaymentRecord,
)

_ZERO = decimal.Decimal("0")


def _f(x) -> float:
    return float(x) if x is not None else 0.0


def _prior_advances(db: Session, *, active_only: bool = False) -> List[FinancialObligation]:
    stmt = select(FinancialObligation).where(
        FinancialObligation.obligation_type == ObligationType.PRIOR_ADVANCE)
    if active_only:
        stmt = stmt.where(FinancialObligation.status == ObligationStatus.ACTIVE)
    return list(db.execute(stmt).scalars().all())


def _funded_recs(db: Session) -> List[Recommendation]:
    return list(db.execute(
        select(Recommendation).where(Recommendation.human_decision.in_(
            [HumanDecision.APPROVED, HumanDecision.MODIFIED]))).scalars().all())


def _delinquency(db: Session) -> List[AdvanceDelinquency]:
    return list(db.execute(select(AdvanceDelinquency)).scalars().all())


def _month(d: datetime.date) -> str:
    return "%04d-%02d" % (d.year, d.month)


# ---- summary ----------------------------------------------------------------
def summary(db: Session, as_of: Optional[datetime.date] = None) -> Dict[str, Any]:
    active = _prior_advances(db, active_only=True)
    funded = _funded_recs(db)
    dq = _delinquency(db)

    outstanding = sum((decimal.Decimal(str(o.outstanding_balance or 0)) for o in active), _ZERO)
    disbursed = sum((decimal.Decimal(str(r.final_amount or 0)) for r in funded), _ZERO)
    n_funded = len(funded)
    n_dq = len(dq)
    defaulted = sum(1 for d in dq if d.ever_defaulted)
    written_off = sum(1 for d in dq if d.delinquency_state == DelinquencyState.WRITTEN_OFF)

    rp = repayment_performance(db)
    return {
        "as_of": (as_of or datetime.date.today()).isoformat(),
        "active_advances": len(active),
        "employees_with_advances": len({o.employee_id for o in active}),
        "outstanding_exposure": float(outstanding),
        "total_disbursed": float(disbursed),
        "funded_advances": n_funded,
        "average_advance_size": round(float(disbursed) / n_funded, 2) if n_funded else 0.0,
        "default_rate": round(defaulted / n_dq, 4) if n_dq else None,
        "write_off_rate": round(written_off / n_dq, 4) if n_dq else None,
        "on_time_repayment_rate": rp["on_time_rate"],
        "delinquency_distribution": _bucket_counts(dq),
    }


def _bucket_counts(dq: List[AdvanceDelinquency]) -> Dict[str, int]:
    counts = {s.value: 0 for s in DelinquencyState}
    for d in dq:
        counts[d.delinquency_state.value] += 1
    return counts


# ---- delinquency buckets ----------------------------------------------------
def delinquency_buckets(db: Session) -> Dict[str, Any]:
    dq = _delinquency(db)
    buckets: Dict[str, Dict[str, Any]] = {
        s.value: {"count": 0, "outstanding": 0.0} for s in DelinquencyState}
    for d in dq:
        b = buckets[d.delinquency_state.value]
        b["count"] += 1
        b["outstanding"] += _f(d.outstanding_amount)
    for b in buckets.values():
        b["outstanding"] = round(b["outstanding"], 2)
    return {"buckets": buckets, "total": len(dq)}


# ---- vintage / cohort -------------------------------------------------------
def vintage_analysis(db: Session) -> List[Dict[str, Any]]:
    funded = _funded_recs(db)
    dq = {d.recommendation_id: d for d in _delinquency(db)}
    cohorts: Dict[str, Dict[str, Any]] = collections.defaultdict(
        lambda: {"count": 0, "defaulted": 0, "disbursed": 0.0})
    for r in funded:
        if r.human_decision_at is None:
            continue
        c = cohorts[_month(r.human_decision_at.date())]
        c["count"] += 1
        c["disbursed"] += _f(r.final_amount)
        d = dq.get(r.id)
        if d is not None and d.ever_defaulted:
            c["defaulted"] += 1
    out = []
    for month in sorted(cohorts):
        c = cohorts[month]
        out.append({
            "cohort": month, "count": c["count"], "defaulted": c["defaulted"],
            "disbursed": round(c["disbursed"], 2),
            "default_rate": round(c["defaulted"] / c["count"], 4) if c["count"] else 0.0,
        })
    return out


# ---- roll rates -------------------------------------------------------------
def roll_rates(
    db: Session, *, from_date: Optional[datetime.date] = None,
    to_date: Optional[datetime.date] = None,
) -> List[Dict[str, Any]]:
    stmt = select(DelinquencyTransition)
    if from_date is not None:
        stmt = stmt.where(DelinquencyTransition.as_of >= from_date)
    if to_date is not None:
        stmt = stmt.where(DelinquencyTransition.as_of <= to_date)
    transitions = db.execute(stmt).scalars().all()
    matrix: Dict[tuple, int] = collections.Counter()
    for t in transitions:
        frm = t.from_state.value if t.from_state is not None else "new"
        matrix[(frm, t.to_state.value)] += 1
    return [{"from_state": frm, "to_state": to, "count": n}
            for (frm, to), n in sorted(matrix.items())]


# ---- trends -----------------------------------------------------------------
def trends(db: Session) -> List[Dict[str, Any]]:
    funded = _funded_recs(db)
    dq = _delinquency(db)
    series: Dict[str, Dict[str, Any]] = collections.defaultdict(
        lambda: {"disbursed": 0.0, "advances": 0, "defaults": 0})
    for r in funded:
        if r.human_decision_at is None:
            continue
        s = series[_month(r.human_decision_at.date())]
        s["disbursed"] += _f(r.final_amount)
        s["advances"] += 1
    for d in dq:
        if d.entered_default_at is not None:
            series[_month(d.entered_default_at)]["defaults"] += 1
    out = []
    for month in sorted(series):
        s = series[month]
        out.append({"month": month, "disbursed": round(s["disbursed"], 2),
                    "advances": s["advances"], "defaults": s["defaults"]})
    return out


# ---- concentration ----------------------------------------------------------
def concentration(db: Session, *, top_n: int = 5) -> Dict[str, Any]:
    active = _prior_advances(db, active_only=True)
    emp_ids = {o.employee_id for o in active}
    employees = {e.id: e for e in db.execute(
        select(Employee).where(Employee.id.in_(emp_ids))).scalars().all()} if emp_ids else {}

    by_dept: Dict[str, float] = collections.defaultdict(float)
    by_type: Dict[str, float] = collections.defaultdict(float)
    by_emp: Dict[str, float] = collections.defaultdict(float)
    for o in active:
        e = employees.get(o.employee_id)
        bal = _f(o.outstanding_balance)
        by_dept[(e.department if e and e.department else "unspecified")] += bal
        by_type[(e.employment_type.value if e and e.employment_type else "unspecified")] += bal
        by_emp[str(o.employee_id)] += bal
    top = sorted(by_emp.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
    return {
        "by_department": {k: round(v, 2) for k, v in sorted(by_dept.items())},
        "by_employment_type": {k: round(v, 2) for k, v in sorted(by_type.items())},
        "top_exposures": [{"employee_id": eid, "outstanding": round(v, 2)} for eid, v in top],
    }


# ---- early warning ----------------------------------------------------------
def early_warning(db: Session, as_of: Optional[datetime.date] = None) -> Dict[str, Any]:
    as_of = as_of or datetime.date.today()
    dq = _delinquency(db)
    n = len(dq)
    fpd = sum(1 for d in dq if d.first_payment_default)
    rising_states = (DelinquencyState.DPD_1_29, DelinquencyState.DPD_30_59,
                     DelinquencyState.DPD_60_89, DelinquencyState.DPD_90_PLUS)
    rising = sum(1 for d in dq if d.delinquency_state in rising_states)
    recent_defaults = sum(
        1 for d in dq if d.entered_default_at is not None
        and (as_of - d.entered_default_at).days <= 30)
    return {
        "as_of": as_of.isoformat(),
        "first_payment_default_rate": round(fpd / n, 4) if n else None,
        "delinquent_advances": rising,
        "recent_defaults_30d": recent_defaults,
        "total_tracked": n,
    }


# ---- repayment performance --------------------------------------------------
def repayment_performance(db: Session) -> Dict[str, Any]:
    records = list(db.execute(select(RepaymentRecord)).scalars().all())
    paid = [r for r in records if r.status == RepaymentStatus.PAID and r.paid_at is not None]
    on_time = [r for r in paid if r.paid_at.date() <= r.due_date]
    missed = [r for r in records if r.status == RepaymentStatus.MISSED]
    partial = [r for r in records if r.status == RepaymentStatus.PARTIALLY_PAID]
    days = [(r.paid_at.date() - r.due_date).days for r in paid]
    return {
        "installments": len(records),
        "paid": len(paid),
        "on_time_rate": round(len(on_time) / len(paid), 4) if paid else None,
        "missed": len(missed),
        "partial": len(partial),
        "avg_days_to_pay": round(sum(days) / len(days), 2) if days else None,
    }
