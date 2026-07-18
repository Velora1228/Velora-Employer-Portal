"""End-to-end: an approved advance creates an obligation that the NEXT request's
affordability check must see (closes the in-flight-advance loop, source spec H)."""
from sqlalchemy import select

from App.Core.enums import EligibilityResult, UserRole
from App.Db.models import FinancialObligation
from App.Db.session import tenant_session
from App.Services import engine_service, policy_service, request_service
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def test_inflight_advance_reduces_next_affordability(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    finance = principal_for(UserRole.FINANCE_OFFICER, cid)
    admin = principal_for(UserRole.COMPANY_ADMIN, cid)

    with tenant_session(cid) as db:
        # allow more than one concurrent advance so we isolate the affordability
        # effect from the concurrency limit
        policy_service.publish_policy(db, admin, {"max_concurrent_advances": 5})

        # Advance 1: 2400 over 3 months -> 800/month deduction, approved.
        # (2400 stays under the pct-of-salary cap of 2500, so it is granted in full.)
        req1 = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 2400,
                     "requested_period_months": 3})
        rec1 = engine_service.assess(db, hr, req1)
        assert float(rec1.affordability_cap_amount) == 4500.0  # capacity 1500 * 3
        request_service.decide(db, finance, req1.id, {"action": "approve"})

        ob = db.execute(select(FinancialObligation).where(
            FinancialObligation.source_recommendation_id == rec1.id)).scalar_one()
        assert float(ob.monthly_deduction) == 800.0

        # Advance 2: capacity is now 1500 - 800 = 700/month, so affordability drops.
        req2 = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 3000,
                     "requested_period_months": 3})
        rec2 = engine_service.assess(db, hr, req2)
        assert rec2.eligibility_result == EligibilityResult.ELIGIBLE
        assert float(rec2.affordability_cap_amount) == 2100.0  # 700 * 3, reduced
