"""Security blocker: advance requests & recommendations are tenant-isolated. A
reviewer in one company cannot read another company's request, even by id."""
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)


def _tenant(migrate_engine, tag):
    cid = make_company_with_policy(migrate_engine, name="Co-%s" % tag)
    eid = make_employee(migrate_engine, cid, "E-%s" % tag)
    set_employee(migrate_engine, eid, net_salary=20000)
    make_user(migrate_engine, cid, "hr-%s@co.com" % tag, "hr_manager")
    return cid, eid


def test_request_is_invisible_across_tenants(client, migrate_engine):
    _, eid_a = _tenant(migrate_engine, "a")
    _tenant(migrate_engine, "b")
    hr_a = bearer(access_for(client, "hr-a@co.com"))
    hr_b = bearer(access_for(client, "hr-b@co.com"))

    rid = client.post("/api/v1/requests", headers=hr_a,
                      json={"employee_id": str(eid_a), "requested_amount": 3000,
                            "requested_period_months": 3}).json()["request"]["id"]

    # tenant A sees it; tenant B gets 404 (RLS makes the row not exist for B)
    assert client.get("/api/v1/requests/%s" % rid, headers=hr_a).status_code == 200
    assert client.get("/api/v1/requests/%s" % rid, headers=hr_b).status_code == 404
    assert client.get("/api/v1/requests/%s/recommendation" % rid,
                      headers=hr_b).status_code == 404

    # B's queue never contains A's request
    listed = client.get("/api/v1/requests", headers=hr_b).json()["items"]
    assert all(item["id"] != rid for item in listed)


def test_tenant_b_cannot_decide_tenant_a_request(client, migrate_engine):
    _, eid_a = _tenant(migrate_engine, "a")
    cid_b, _ = _tenant(migrate_engine, "b")
    make_user(migrate_engine, cid_b, "fin-b@co.com", "finance_officer")
    hr_a = bearer(access_for(client, "hr-a@co.com"))
    fin_b = bearer(access_for(client, "fin-b@co.com"))

    rid = client.post("/api/v1/requests", headers=hr_a,
                      json={"employee_id": str(eid_a), "requested_amount": 3000,
                            "requested_period_months": 3}).json()["request"]["id"]
    # finance in B has the decide permission but cannot see A's request -> 404
    resp = client.post("/api/v1/requests/%s/decision" % rid, headers=fin_b,
                       json={"action": "approve"})
    assert resp.status_code == 404
