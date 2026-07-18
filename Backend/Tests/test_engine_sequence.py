"""The corrected engine sequence: affordability is computed on the horizon-capped
period, NOT the originally requested one. This is the locked bug fix."""
import calendar
import datetime

from App.Core.enums import RequestStatus, UserRole
from App.Db.session import tenant_session
from App.Services import engine_service, request_service
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def _months_ahead(n):
    t = datetime.date.today()
    m = t.month - 1 + n
    y, mo = t.year + m // 12, m % 12 + 1
    return datetime.date(y, mo, min(t.day, calendar.monthrange(y, mo)[1]))


def test_affordability_uses_horizon_capped_period_not_requested(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    # net 5000; contract ends in 3 months -> horizon caps the 6-month request to 3.
    set_employee(migrate_engine, eid, net_salary=5000, gross_salary=6000,
                 contract_end_date=_months_ahead(3))
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 30000,
                     "requested_period_months": 6})
        rec = engine_service.assess(db, hr, req)

        assert rec.horizon_capped_period_months == 3
        # capacity = 5000 * 0.30 = 1500/mo; over the FINAL 3 months = 4500.
        # If affordability were (wrongly) computed on the requested 6 months it
        # would be 9000 — this assertion is the regression guard.
        assert float(rec.affordability_cap_amount) == 4500.0
        assert rec.recommended_period_months == 3
        assert req.status == RequestStatus.READY_FOR_REVIEW


def test_policy_period_cap_applies_when_shorter_than_request(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=10000)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        # request 12 months, but policy max_repayment_period_months = 6
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 1000,
                     "requested_period_months": 12})
        rec = engine_service.assess(db, hr, req)
        assert rec.horizon_capped_period_months == 6
        assert rec.explanation_json["sequence"]["caps_applied"]["policy_max_period"] == 6
