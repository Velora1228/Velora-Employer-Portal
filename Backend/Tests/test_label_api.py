"""Label HTTP surface: ops-triggered generation (super_admin), compliance reads
coverage/history, definition publish is platform-only, employees denied."""
import datetime

from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)


def _tenant(client, migrate_engine, tag="l", net=20000):
    cid = make_company_with_policy(migrate_engine, name="Co-%s" % tag)
    eid = make_employee(migrate_engine, cid, "E1-%s" % tag)
    set_employee(migrate_engine, eid, net_salary=net)
    make_user(migrate_engine, cid, "hr-%s@co.com" % tag, "hr_manager")
    make_user(migrate_engine, cid, "fin-%s@co.com" % tag, "finance_officer")
    make_user(migrate_engine, cid, "comp-%s@co.com" % tag, "compliance_officer")
    make_user(migrate_engine, cid, "emp-%s@co.com" % tag, "employee", employee_id=eid)
    make_user(migrate_engine, None, "super-%s@velora.io" % tag, "super_admin")
    return cid, eid


def _fund_and_settle(client, migrate_engine, tag):
    cid, eid = _tenant(client, migrate_engine, tag=tag)
    hr = bearer(access_for(client, "hr-%s@co.com" % tag))
    fin = bearer(access_for(client, "fin-%s@co.com" % tag))
    rid = client.post("/api/v1/requests", headers=hr,
                      json={"employee_id": str(eid), "requested_amount": 3000,
                            "requested_period_months": 3}).json()["request"]["id"]
    rec_id = client.post("/api/v1/requests/%s/decision" % rid, headers=fin,
                         json={"action": "approve"}).json()["id"]
    client.post("/api/v1/advances/%s/payments" % rec_id, headers=fin,
                json={"amount": 3000})
    return cid, rec_id


def test_ops_generate_then_compliance_reads(client, migrate_engine):
    cid, rec_id = _fund_and_settle(client, migrate_engine, "l1")
    su = bearer(access_for(client, "super-l1@velora.io"))
    comp = bearer(access_for(client, "comp-l1@co.com"))

    gen = client.post("/api/v1/ops/labels/generate", headers=su,
                      json={"as_of": str(datetime.date.today())})
    assert gen.status_code == 200, gen.text
    assert gen.json()["by_outcome"].get("good", 0) >= 1

    hist = client.get("/api/v1/labels/%s" % rec_id, headers=comp)
    assert hist.status_code == 200
    assert hist.json()["items"][-1]["outcome"] == "good"

    cov = client.get("/api/v1/labels/coverage", headers=comp)
    assert cov.status_code == 200
    assert cov.json()["good"] >= 1


def test_employee_cannot_read_or_generate(client, migrate_engine):
    cid, rec_id = _fund_and_settle(client, migrate_engine, "l2")
    emp = bearer(access_for(client, "emp-l2@co.com"))
    assert client.get("/api/v1/labels/coverage", headers=emp).status_code == 403
    assert client.post("/api/v1/ops/labels/generate", headers=emp,
                       json={"as_of": str(datetime.date.today())}).status_code == 403


def test_definition_publish_is_platform_only(client, migrate_engine):
    cid, eid = _tenant(client, migrate_engine, tag="l3")
    comp = bearer(access_for(client, "comp-l3@co.com"))
    su = bearer(access_for(client, "super-l3@velora.io"))

    denied = client.post("/api/v1/label-definitions", headers=comp,
                         json={"config": {"default_dpd_threshold": 60}})
    assert denied.status_code == 403

    ok = client.post("/api/v1/label-definitions", headers=su,
                     json={"config": {"default_dpd_threshold": 60}, "notes": "tune"})
    assert ok.status_code == 201, ok.text
    assert ok.json()["version"] == 2
    assert ok.json()["config_json"]["default_dpd_threshold"] == 60
