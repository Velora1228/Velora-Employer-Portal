"""Portfolio HTTP surface: employer roles read analytics; employees are denied."""
import datetime

from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)


def _tenant(client, migrate_engine, tag="pt"):
    cid = make_company_with_policy(migrate_engine, name="Co-%s" % tag)
    eid = make_employee(migrate_engine, cid, "E1-%s" % tag)
    set_employee(migrate_engine, eid, net_salary=20000)
    make_user(migrate_engine, cid, "hr-%s@co.com" % tag, "hr_manager")
    make_user(migrate_engine, cid, "fin-%s@co.com" % tag, "finance_officer")
    make_user(migrate_engine, cid, "emp-%s@co.com" % tag, "employee", employee_id=eid)
    # fund one advance so summary has content
    hr = bearer(access_for(client, "hr-%s@co.com" % tag))
    fin = bearer(access_for(client, "fin-%s@co.com" % tag))
    rid = client.post("/api/v1/requests", headers=hr,
                      json={"employee_id": str(eid), "requested_amount": 3000,
                            "requested_period_months": 3}).json()["request"]["id"]
    client.post("/api/v1/requests/%s/decision" % rid, headers=fin,
                json={"action": "approve"})
    return cid, tag


def test_hr_and_finance_read_portfolio(client, migrate_engine):
    cid, tag = _tenant(client, migrate_engine, "pt1")
    for who in ("hr", "fin"):
        hdr = bearer(access_for(client, "%s-pt1@co.com" % who))
        s = client.get("/api/v1/portfolio/summary", headers=hdr)
        assert s.status_code == 200, s.text
        assert s.json()["funded_advances"] == 1
        for path in ("delinquency", "vintage", "roll-rates", "trends",
                     "concentration", "early-warning", "repayment-performance"):
            assert client.get("/api/v1/portfolio/%s" % path, headers=hdr).status_code == 200


def test_employee_cannot_read_portfolio(client, migrate_engine):
    cid, tag = _tenant(client, migrate_engine, "pt2")
    emp = bearer(access_for(client, "emp-pt2@co.com"))
    assert client.get("/api/v1/portfolio/summary", headers=emp).status_code == 403
