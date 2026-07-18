"""Advance-request HTTP surface: end-to-end create+assess+decide, RBAC on the
decide verb, and owner-scoped recommendation reads."""
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)


def _tenant(client, migrate_engine, tag="a", net=20000):
    cid = make_company_with_policy(migrate_engine, name="Co-%s" % tag)
    eid = make_employee(migrate_engine, cid, "E1-%s" % tag)
    set_employee(migrate_engine, eid, net_salary=net)
    make_user(migrate_engine, cid, "hr-%s@co.com" % tag, "hr_manager")
    make_user(migrate_engine, cid, "fin-%s@co.com" % tag, "finance_officer")
    make_user(migrate_engine, cid, "emp-%s@co.com" % tag, "employee", employee_id=eid)
    return cid, eid


def test_hr_creates_and_finance_approves(client, migrate_engine):
    cid, eid = _tenant(client, migrate_engine)
    hr = bearer(access_for(client, "hr-a@co.com"))
    fin = bearer(access_for(client, "fin-a@co.com"))

    r = client.post("/api/v1/requests", headers=hr,
                    json={"employee_id": str(eid), "requested_amount": 3000,
                          "requested_period_months": 3})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["request"]["status"] == "ready_for_review"
    assert body["recommendation"]["approval_recommendation"] == "recommend_approve"
    rid = body["request"]["id"]

    d = client.post("/api/v1/requests/%s/decision" % rid, headers=fin,
                    json={"action": "approve"})
    assert d.status_code == 200, d.text
    assert d.json()["status"] == "approved"
    assert float(d.json()["final_amount"]) == 3000.0


def test_employee_creates_own_and_reads_recommendation(client, migrate_engine):
    cid, eid = _tenant(client, migrate_engine)
    emp = bearer(access_for(client, "emp-a@co.com"))
    r = client.post("/api/v1/requests", headers=emp,
                    json={"requested_amount": 2000, "requested_period_months": 2})
    assert r.status_code == 201, r.text
    rid = r.json()["request"]["id"]
    assert r.json()["request"]["employee_id"] == str(eid)

    rec = client.get("/api/v1/requests/%s/recommendation" % rid, headers=emp)
    assert rec.status_code == 200
    assert rec.json()["eligibility_result"] == "eligible"


def test_employee_cannot_decide(client, migrate_engine):
    cid, eid = _tenant(client, migrate_engine)
    hr = bearer(access_for(client, "hr-a@co.com"))
    emp = bearer(access_for(client, "emp-a@co.com"))
    rid = client.post("/api/v1/requests", headers=hr,
                      json={"employee_id": str(eid), "requested_amount": 3000,
                            "requested_period_months": 3}).json()["request"]["id"]
    denied = client.post("/api/v1/requests/%s/decision" % rid, headers=emp,
                         json={"action": "approve"})
    assert denied.status_code == 403


def test_hr_cannot_decide(client, migrate_engine):
    cid, eid = _tenant(client, migrate_engine)
    hr = bearer(access_for(client, "hr-a@co.com"))
    rid = client.post("/api/v1/requests", headers=hr,
                      json={"employee_id": str(eid), "requested_amount": 3000,
                            "requested_period_months": 3}).json()["request"]["id"]
    denied = client.post("/api/v1/requests/%s/decision" % rid, headers=hr,
                         json={"action": "approve"})
    assert denied.status_code == 403


def test_recommendation_read_is_owner_scoped(client, migrate_engine):
    cid, e1 = _tenant(client, migrate_engine)
    # a second employee in the same tenant
    e2 = make_employee(migrate_engine, cid, "E2-a")
    set_employee(migrate_engine, e2, net_salary=20000)
    make_user(migrate_engine, cid, "emp2-a@co.com", "employee", employee_id=e2)

    emp1 = bearer(access_for(client, "emp-a@co.com"))
    emp2 = bearer(access_for(client, "emp2-a@co.com"))
    rid = client.post("/api/v1/requests", headers=emp1,
                      json={"requested_amount": 2000, "requested_period_months": 2}
                      ).json()["request"]["id"]
    # emp2 must not see emp1's request or recommendation
    assert client.get("/api/v1/requests/%s" % rid, headers=emp2).status_code == 404
    assert client.get("/api/v1/requests/%s/recommendation" % rid,
                      headers=emp2).status_code == 404
