"""Settlement closes the affordability loop: repaying an advance decrements and
closes its FinancialObligation, so a repeat borrower's capacity recovers. This is
the M4-latent-bug regression — before M6 the obligation was created active and
never settled."""
from sqlalchemy import select

from App.Core.enums import EligibilityResult, ObligationStatus, UserRole
from App.Db.models import FinancialObligation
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


def _obligation(db, rec_id):
    return db.execute(select(FinancialObligation).where(
        FinancialObligation.source_recommendation_id == rec_id)).scalar_one()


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


def test_partial_repayment_reduces_balance_keeps_active(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        assert float(_obligation(db, rec.id).outstanding_balance) == 3000.0
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=1000)
        ob = _obligation(db, rec.id)
        assert float(ob.outstanding_balance) == 2000.0
        assert ob.status == ObligationStatus.ACTIVE


def test_full_repayment_closes_obligation(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=3000)
        ob = _obligation(db, rec.id)
        assert float(ob.outstanding_balance) == 0.0
        assert ob.status == ObligationStatus.CLOSED


def test_closed_obligation_unblocks_next_request(app_engine, migrate_engine):
    """The core M4-bug regression: with max_concurrent_advances=1, a second
    request is blocked while the first advance is active, and becomes eligible
    again only once the first is fully repaid and its obligation closes."""
    cid, eid = _setup(migrate_engine)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        first = _approve(db, cid, eid, amount=3000, period=3)

        # While the first advance is active, a new request hits the concurrent cap.
        req2 = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 3000,
                     "requested_period_months": 3})
        blocked = engine_service.assess(db, hr, req2)
        assert blocked.eligibility_result == EligibilityResult.NOT_ELIGIBLE
        assert any("concurrent-advance" in r
                   for r in blocked.not_eligible_reasons_json["reasons"])

        # Repay the first advance in full -> its obligation closes.
        settlement_service.post_payment(db, _finance(cid), first.id, amount=3000)
        assert _obligation(db, first.id).status == ObligationStatus.CLOSED

        # A fresh request is now eligible again (no in-flight advance counted).
        req3 = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 3000,
                     "requested_period_months": 3})
        allowed = engine_service.assess(db, hr, req3)
        assert allowed.eligibility_result == EligibilityResult.ELIGIBLE
