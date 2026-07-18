"""Train/serve skew: a fresh recommendation matches its snapshot exactly; a
change to the underlying data is detected as a per-feature diff."""
from App.Core.enums import UserRole
from App.Db.session import tenant_session
from App.Services import engine_service, request_service, skew_service
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    principal_for,
    set_employee,
)


def _assess(db, cid, eid):
    hr = principal_for(UserRole.HR_MANAGER, cid)
    req = request_service.create_request(
        db, hr, {"employee_id": str(eid), "requested_amount": 1000,
                 "requested_period_months": 3})
    engine_service.assess(db, hr, req)
    return req


def test_fresh_recommendation_has_no_skew(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    with tenant_session(cid) as db:
        req = _assess(db, cid, eid)
        result = skew_service.check_request_skew(db, req.id)
        assert result["matched"] is True
        assert result["diffs"] == []


def test_data_change_is_detected(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    with tenant_session(cid) as db:
        req = _assess(db, cid, eid)
    # mutate the employee after the decision was frozen
    set_employee(migrate_engine, eid, net_salary=9999)
    with tenant_session(cid) as db:
        result = skew_service.check_request_skew(db, req.id)
        assert result["matched"] is False
        changed = {d["feature"] for d in result["diffs"]}
        assert "net_salary" in changed


def test_feature_skew_endpoint_rbac(client, migrate_engine):
    cid = make_company_with_policy(migrate_engine, "Acme")
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=20000)
    make_user(migrate_engine, cid, "hr@acme.com", "hr_manager")
    make_user(migrate_engine, cid, "comp@acme.com", "compliance_officer")
    make_user(migrate_engine, cid, "emp@acme.com", "employee", employee_id=eid)
    hr = bearer(access_for(client, "hr@acme.com"))
    rid = client.post("/api/v1/requests", headers=hr,
                      json={"employee_id": str(eid), "requested_amount": 1000,
                            "requested_period_months": 3}).json()["request"]["id"]

    comp = bearer(access_for(client, "comp@acme.com"))
    emp = bearer(access_for(client, "emp@acme.com"))
    ok = client.get("/api/v1/requests/%s/feature-skew" % rid, headers=comp)
    assert ok.status_code == 200 and ok.json()["matched"] is True
    assert client.get("/api/v1/requests/%s/feature-skew" % rid,
                      headers=emp).status_code == 403
