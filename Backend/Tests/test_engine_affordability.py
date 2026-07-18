"""Affordability & amount capping: disposable income, existing obligations, and
policy caps combine to the most restrictive recommended amount."""
from sqlalchemy import text

from App.Core.enums import UserRole
from App.Db.session import tenant_session
from App.Services import engine_service, request_service
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def _add_active_advance(migrate_engine, cid, eid, monthly):
    with migrate_engine.begin() as c:
        c.execute(text(
            "INSERT INTO financial_obligations "
            "(company_id, employee_id, obligation_type, monthly_deduction, status) "
            "VALUES (:c,:e,'emi',:m,'active')"),
            {"c": str(cid), "e": str(eid), "m": monthly})


def test_existing_obligations_reduce_affordable_amount(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    _add_active_advance(migrate_engine, cid, eid, 1000)  # existing EMI
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 10000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)
        # capacity = 5000*0.30 - 1000 = 500/mo; over 3 months = 1500
        assert float(rec.affordability_cap_amount) == 1500.0


def test_pct_of_salary_cap_binds(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)  # pct cap = 0.5 * 5000 = 2500
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 9000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)
        # affordability = 4500, pct cap = 2500 -> amount = 2500
        assert float(rec.recommended_amount) == 2500.0
        assert rec.explanation_json["sequence"]["caps_applied"]["binding_amount_cap"] \
            == "policy_pct_of_salary"


def test_full_request_granted_when_within_all_caps(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=20000)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 3000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)
        assert float(rec.recommended_amount) == 3000.0
        assert rec.approval_recommendation.value == "recommend_approve"
