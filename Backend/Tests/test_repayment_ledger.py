"""The repayment ledger is append-only and authoritative: reversals, waivers, and
write-offs are new events that re-derive the projection; the raw rows can never be
updated or deleted."""
import datetime

import pytest
from sqlalchemy import select, text

from App.Core.enums import (
    ObligationStatus,
    RepaymentEventType,
    RepaymentStatus,
    UserRole,
)
from App.Core.errors import ConflictError, ValidationError
from App.Db.models import FinancialObligation, RepaymentRecord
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


def _approve(db, cid, eid, amount=3000, period=3):
    hr = principal_for(UserRole.HR_MANAGER, cid)
    req = request_service.create_request(
        db, hr, {"employee_id": str(eid), "requested_amount": amount,
                 "requested_period_months": period})
    engine_service.assess(db, hr, req)
    return request_service.decide(db, _finance(cid), req.id, {"action": "approve"})


def _setup(migrate_engine, net=20000):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=net)
    return cid, eid


def _obligation(db, rec_id):
    return db.execute(select(FinancialObligation).where(
        FinancialObligation.source_recommendation_id == rec_id)).scalar_one()


def _schedule(db, rec_id):
    return db.execute(select(RepaymentRecord).where(
        RepaymentRecord.recommendation_id == rec_id)
        .order_by(RepaymentRecord.installment_number)).scalars().all()


def test_ledger_rows_cannot_be_updated_or_deleted(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid)
        ev = settlement_service.post_payment(db, _finance(cid), rec.id, amount=1000)
    with tenant_session(cid) as db:
        with pytest.raises(Exception):
            db.execute(text("UPDATE repayment_events SET amount = 0 WHERE id = :i"),
                       {"i": str(ev.id)})
    with tenant_session(cid) as db:
        with pytest.raises(Exception):
            db.execute(text("DELETE FROM repayment_events WHERE id = :i"),
                       {"i": str(ev.id)})


def test_reversal_nullifies_a_payment(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        pay = settlement_service.post_payment(db, _finance(cid), rec.id, amount=3000)
        assert _obligation(db, rec.id).status == ObligationStatus.CLOSED

        settlement_service.reverse_payment(db, _finance(cid), pay.id, "bounced deduction")
        ob = _obligation(db, rec.id)
        assert ob.status == ObligationStatus.ACTIVE
        assert float(ob.outstanding_balance) == 3000.0
        assert all(r.status == RepaymentStatus.SCHEDULED for r in _schedule(db, rec.id))


def test_cannot_reverse_twice(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid)
        pay = settlement_service.post_payment(db, _finance(cid), rec.id, amount=1000)
        settlement_service.reverse_payment(db, _finance(cid), pay.id, "first reversal")
        with pytest.raises(ConflictError):
            settlement_service.reverse_payment(db, _finance(cid), pay.id, "again")


def test_waiver_settles_installment_without_cash(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        admin = principal_for(UserRole.COMPANY_ADMIN, cid)
        settlement_service.waive(db, admin, rec.id, installment_number=1,
                                 reason="hardship")
        rows = _schedule(db, rec.id)
        assert rows[0].status == RepaymentStatus.WAIVED
        # Waiver reduces the outstanding balance like a payment would.
        assert float(_obligation(db, rec.id).outstanding_balance) == 2000.0


def test_write_off_closes_remaining_balance(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        admin = principal_for(UserRole.COMPANY_ADMIN, cid)
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=1000)
        ev = settlement_service.write_off(db, admin, rec.id, reason="uncollectable")
        assert ev.event_type == RepaymentEventType.WRITE_OFF
        assert float(ev.amount) == 2000.0
        ob = _obligation(db, rec.id)
        assert ob.status == ObligationStatus.CLOSED
        assert float(ob.outstanding_balance) == 0.0
        with pytest.raises(ConflictError):
            settlement_service.write_off(db, admin, rec.id, reason="nothing left")


def test_settlement_requires_disbursed_advance(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 3000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)  # assessed but not decided
        with pytest.raises(ValidationError):
            settlement_service.post_payment(db, _finance(cid), rec.id, amount=100)
