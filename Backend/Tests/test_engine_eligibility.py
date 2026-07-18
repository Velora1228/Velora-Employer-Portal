"""Eligibility gating: tenure, employment horizon, concurrent-advance limit, and
department/role restrictions each produce a not_eligible recommendation."""
import calendar
import datetime

from sqlalchemy import text

from App.Core.enums import ApprovalRecommendation, EligibilityResult, RequestStatus, UserRole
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


def _assess(db, cid, eid, **body):
    hr = principal_for(UserRole.HR_MANAGER, cid)
    payload = {"employee_id": str(eid), "requested_amount": 1000, "requested_period_months": 3}
    payload.update(body)
    req = request_service.create_request(db, hr, payload)
    return engine_service.assess(db, hr, req)


def _assert_not_eligible(rec, needle):
    assert rec.eligibility_result == EligibilityResult.NOT_ELIGIBLE
    assert rec.approval_recommendation == ApprovalRecommendation.RECOMMEND_DECLINE
    assert rec.status == RequestStatus.NOT_ELIGIBLE
    assert any(needle in r for r in rec.not_eligible_reasons_json["reasons"])


def test_below_min_tenure_is_not_eligible(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000,
                 date_of_joining=datetime.date.today())  # tenure 0 < 6
    with tenant_session(cid) as db:
        _assert_not_eligible(_assess(db, cid, eid), "tenure")


def test_concurrent_advance_limit_blocks(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    with migrate_engine.begin() as c:  # one active advance; policy limit is 1
        c.execute(text(
            "INSERT INTO financial_obligations "
            "(company_id, employee_id, obligation_type, monthly_deduction, status) "
            "VALUES (:c,:e,'prior_advance',100,'active')"),
            {"c": str(cid), "e": str(eid)})
    with tenant_session(cid) as db:
        _assert_not_eligible(_assess(db, cid, eid), "concurrent-advance")


def test_department_restriction_blocks(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    # DEFAULT_POLICY denies the "contractor-only-dept" department.
    set_employee(migrate_engine, eid, net_salary=5000, department="contractor-only-dept")
    with tenant_session(cid) as db:
        _assert_not_eligible(_assess(db, cid, eid), "department")


def test_zero_horizon_blocks(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000,
                 contract_end_date=_months_ahead(0))  # ends this month -> horizon 0
    with tenant_session(cid) as db:
        _assert_not_eligible(_assess(db, cid, eid), "horizon")


def test_healthy_employee_is_eligible(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    with tenant_session(cid) as db:
        rec = _assess(db, cid, eid)
        assert rec.eligibility_result == EligibilityResult.ELIGIBLE
        assert rec.status == RequestStatus.READY_FOR_REVIEW
