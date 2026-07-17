"""M3 security invariants: tenant isolation, employee ownership, and the
protected-attribute quarantine staying shut on the employee path."""
import json
import uuid

from sqlalchemy import text

from Tests.conftest import access_for, bearer, make_company, make_employee, make_user


def _create(client, hdr, ext):
    return client.post("/api/v1/employees", headers=hdr, json={
        "employee_external_id": ext, "date_of_joining": "2024-01-01",
        "employment_type": "full_time"}).json()


def test_tenant_isolation_on_employees(client, migrate_engine):
    a = make_company(migrate_engine, "Alpha")
    b = make_company(migrate_engine, "Bravo")
    make_user(migrate_engine, a, "admin@alpha.com", "company_admin")
    make_user(migrate_engine, b, "admin@bravo.com", "company_admin")
    hdr_a = bearer(access_for(client, "admin@alpha.com"))
    hdr_b = bearer(access_for(client, "admin@bravo.com"))

    _create(client, hdr_a, "A1")
    b_emp = _create(client, hdr_b, "B1")

    # A sees only its own roster...
    a_list = client.get("/api/v1/employees", headers=hdr_a).json()["items"]
    assert [e["employee_external_id"] for e in a_list] == ["A1"]
    # ...and cannot fetch B's employee by id (RLS hides it -> 404).
    assert client.get("/api/v1/employees/%s" % b_emp["id"], headers=hdr_a).status_code == 404


def test_employee_role_sees_only_own_record(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    hdr_admin = bearer(access_for(client, "admin@acme.com"))
    mine = _create(client, hdr_admin, "MINE")
    other = _create(client, hdr_admin, "OTHER")

    # A user bound to the MINE employee.
    make_user(migrate_engine, cid, "worker@acme.com", "employee", employee_id=mine["id"])
    hdr_worker = bearer(access_for(client, "worker@acme.com"))

    listed = client.get("/api/v1/employees", headers=hdr_worker).json()["items"]
    assert [e["id"] for e in listed] == [mine["id"]]

    assert client.get("/api/v1/employees/%s" % mine["id"], headers=hdr_worker).status_code == 200
    # Another employee's record is invisible (404, not 403 — no existence leak).
    assert client.get("/api/v1/employees/%s" % other["id"], headers=hdr_worker).status_code == 404
    assert client.get("/api/v1/employees/%s/profile" % other["id"], headers=hdr_worker).status_code == 404


def test_profile_never_exposes_protected_monitor_attributes(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    hdr = bearer(access_for(client, "admin@acme.com"))
    emp = _create(client, hdr, "E1")
    # Seed protected characteristics directly (migrate role bypasses RLS).
    with migrate_engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO employee_monitor_attributes (company_id, employee_id, gender, age_band) "
            "VALUES (:c, :e, 'SENSITIVE_GENDER', 'SENSITIVE_AGE')"),
            {"c": str(cid), "e": emp["id"]})

    profile = client.get("/api/v1/employees/%s/profile" % emp["id"], headers=hdr)
    assert profile.status_code == 200
    body = profile.json()
    assert set(body.keys()) == {"employee", "obligations", "consents", "history"}
    # The quarantined values must appear nowhere in the employee-path response.
    blob = json.dumps(body)
    assert "SENSITIVE_GENDER" not in blob
    assert "SENSITIVE_AGE" not in blob


def test_employee_cannot_write(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    emp = make_employee(migrate_engine, cid, "E1")
    make_user(migrate_engine, cid, "worker@acme.com", "employee", employee_id=emp)
    hdr = bearer(access_for(client, "worker@acme.com"))
    r = client.post("/api/v1/employees", headers=hdr, json={
        "employee_external_id": "NEW", "date_of_joining": "2024-01-01",
        "employment_type": "full_time"})
    assert r.status_code == 403
