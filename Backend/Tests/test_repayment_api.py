"""Repayment settlement HTTP surface: finance records payments, adjust
(waive/write-off) is a separate permission, employees are denied, and the schedule
+ ledger read back correctly."""
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)


def _tenant(client, migrate_engine, tag="r", net=20000):
    cid = make_company_with_policy(migrate_engine, name="Co-%s" % tag)
    eid = make_employee(migrate_engine, cid, "E1-%s" % tag)
    set_employee(migrate_engine, eid, net_salary=net)
    make_user(migrate_engine, cid, "hr-%s@co.com" % tag, "hr_manager")
    make_user(migrate_engine, cid, "fin-%s@co.com" % tag, "finance_officer")
    make_user(migrate_engine, cid, "admin-%s@co.com" % tag, "company_admin")
    make_user(migrate_engine, cid, "emp-%s@co.com" % tag, "employee", employee_id=eid)
    return cid, eid


def _approved_advance(client, migrate_engine, tag):
    cid, eid = _tenant(client, migrate_engine, tag=tag)
    hr = bearer(access_for(client, "hr-%s@co.com" % tag))
    fin = bearer(access_for(client, "fin-%s@co.com" % tag))
    rid = client.post("/api/v1/requests", headers=hr,
                      json={"employee_id": str(eid), "requested_amount": 3000,
                            "requested_period_months": 3}).json()["request"]["id"]
    d = client.post("/api/v1/requests/%s/decision" % rid, headers=fin,
                    json={"action": "approve"})
    return cid, eid, d.json()["id"]  # recommendation id


def test_finance_records_payment_and_reads_schedule(client, migrate_engine):
    cid, eid, rec_id = _approved_advance(client, migrate_engine, "p1")
    fin = bearer(access_for(client, "fin-p1@co.com"))

    pay = client.post("/api/v1/advances/%s/payments" % rec_id, headers=fin,
                      json={"amount": 1000, "installment_number": 1})
    assert pay.status_code == 201, pay.text
    assert pay.json()["event_type"] == "payment_posted"

    sched = client.get("/api/v1/advances/%s/repayments" % rec_id, headers=fin)
    assert sched.status_code == 200
    items = sched.json()["items"]
    assert items[0]["status"] == "paid"
    assert items[1]["status"] == "scheduled"

    ledger = client.get("/api/v1/advances/%s/ledger" % rec_id, headers=fin)
    assert ledger.status_code == 200
    assert len(ledger.json()["items"]) == 1


def test_employee_cannot_record_payment(client, migrate_engine):
    cid, eid, rec_id = _approved_advance(client, migrate_engine, "p2")
    emp = bearer(access_for(client, "emp-p2@co.com"))
    denied = client.post("/api/v1/advances/%s/payments" % rec_id, headers=emp,
                         json={"amount": 1000})
    assert denied.status_code == 403


def test_finance_cannot_write_off_but_admin_can(client, migrate_engine):
    cid, eid, rec_id = _approved_advance(client, migrate_engine, "p3")
    fin = bearer(access_for(client, "fin-p3@co.com"))
    admin = bearer(access_for(client, "admin-p3@co.com"))

    # write-off requires repayment:adjust which finance does not hold
    denied = client.post("/api/v1/advances/%s/write-off" % rec_id, headers=fin,
                         json={"reason": "uncollectable"})
    assert denied.status_code == 403

    ok = client.post("/api/v1/advances/%s/write-off" % rec_id, headers=admin,
                     json={"reason": "uncollectable"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["event_type"] == "write_off"


def test_payment_reversal_via_api(client, migrate_engine):
    cid, eid, rec_id = _approved_advance(client, migrate_engine, "p4")
    fin = bearer(access_for(client, "fin-p4@co.com"))
    pay = client.post("/api/v1/advances/%s/payments" % rec_id, headers=fin,
                      json={"amount": 3000}).json()
    rev = client.post("/api/v1/advances/%s/payments/%s/reverse" % (rec_id, pay["id"]),
                      headers=fin, json={"reason": "bounced"})
    assert rev.status_code == 200, rev.text
    assert rev.json()["event_type"] == "payment_reversed"
    sched = client.get("/api/v1/advances/%s/repayments" % rec_id, headers=fin).json()
    assert all(i["status"] == "scheduled" for i in sched["items"])
