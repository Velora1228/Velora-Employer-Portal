"""Settlement projects the append-only ledger onto the repayment schedule:
payments mark installments paid / partially_paid; the schedule is derived, never
authored directly."""
import datetime

from sqlalchemy import select

from App.Core.enums import RepaymentStatus, UserRole
from App.Db.models import RepaymentRecord
from App.Db.session import tenant_session
from App.Services import engine_service, request_service, settlement_service
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def _finance(cid):
    return principal_for(UserRole.FINANCE_OFFICER, cid)


def _approved_advance(db, cid, eid, amount=3000, period=3):
    hr = principal_for(UserRole.HR_MANAGER, cid)
    req = request_service.create_request(
        db, hr, {"employee_id": str(eid), "requested_amount": amount,
                 "requested_period_months": period})
    engine_service.assess(db, hr, req)
    rec = request_service.decide(db, _finance(cid), req.id, {"action": "approve"})
    return rec


def _setup(migrate_engine, net=20000):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=net)
    return cid, eid


def _schedule(db, rec_id):
    return db.execute(
        select(RepaymentRecord).where(RepaymentRecord.recommendation_id == rec_id)
        .order_by(RepaymentRecord.installment_number)).scalars().all()


def test_full_installment_payment_marks_paid(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approved_advance(db, cid, eid, amount=3000, period=3)
        settlement_service.post_payment(
            db, _finance(cid), rec.id, amount=1000, installment_number=1)
        rows = _schedule(db, rec.id)
        assert rows[0].status == RepaymentStatus.PAID
        assert float(rows[0].amount_paid) == 1000.0
        assert rows[0].paid_at is not None
        assert rows[1].status == RepaymentStatus.SCHEDULED


def test_partial_payment_marks_partially_paid(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approved_advance(db, cid, eid, amount=3000, period=3)
        settlement_service.post_payment(
            db, _finance(cid), rec.id, amount=400, installment_number=1)
        rows = _schedule(db, rec.id)
        assert rows[0].status == RepaymentStatus.PARTIALLY_PAID
        assert float(rows[0].amount_paid) == 400.0
        assert rows[0].paid_at is None


def test_untargeted_payment_waterfalls_earliest_first(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approved_advance(db, cid, eid, amount=3000, period=3)
        # 2500 with no target: covers installment 1 (1000) + 2 (1000) fully, 500 into 3.
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=2500)
        rows = _schedule(db, rec.id)
        assert rows[0].status == RepaymentStatus.PAID
        assert rows[1].status == RepaymentStatus.PAID
        assert rows[2].status == RepaymentStatus.PARTIALLY_PAID
        assert float(rows[2].amount_paid) == 500.0


def test_reprojection_is_idempotent_and_deterministic(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approved_advance(db, cid, eid, amount=3000, period=3)
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=1500)
        first = [(r.status, float(r.amount_paid or 0)) for r in _schedule(db, rec.id)]
        # Re-projecting the same ledger yields exactly the same schedule.
        settlement_service._reproject(db, rec)
        again = [(r.status, float(r.amount_paid or 0)) for r in _schedule(db, rec.id)]
        assert first == again
