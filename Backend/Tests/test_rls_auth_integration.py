"""Security invariants (release blockers): the properties that keep the M1 RLS
guarantee real once live authentication drives it."""
import pytest
from sqlalchemy import text

from App.Core import jwt as tokens
from Tests.conftest import (
    access_for,
    app_context,
    bearer,
    make_company,
    make_employee,
    make_user,
)


def test_tenant_a_token_cannot_see_tenant_b_users(client, migrate_engine):
    """Driven through Deps so the SET LOCAL derivation is exercised, not bypassed."""
    a = make_company(migrate_engine, "Alpha")
    b = make_company(migrate_engine, "Bravo")
    make_user(migrate_engine, a, "admin@alpha.com", "company_admin")
    make_user(migrate_engine, a, "hr@alpha.com", "hr_manager")
    make_user(migrate_engine, b, "admin@bravo.com", "company_admin")

    access = access_for(client, "admin@alpha.com")
    emails = {u["email"] for u in client.get("/api/v1/users", headers=bearer(access)).json()}
    assert emails == {"admin@alpha.com", "hr@alpha.com"}
    assert "admin@bravo.com" not in emails


def test_auth_lookup_context_is_confined_to_users(client, app_engine, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    make_employee(migrate_engine, cid, "E1")

    with app_context(app_engine, auth_lookup=True) as conn:
        # Permitted: resolve a login identity.
        users = conn.execute(text("SELECT count(*) FROM users")).scalar()
        assert users >= 1
        # Denied by omission: no auth_lookup exception on employees -> 0 rows.
        employees = conn.execute(text("SELECT count(*) FROM employees")).scalar()
        assert employees == 0


def test_auth_lookup_context_cannot_write_users(client, app_engine, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    with app_context(app_engine, auth_lookup=True) as conn:
        with pytest.raises(Exception):
            conn.execute(text(
                "INSERT INTO users (company_id,email,password_hash,role) "
                "VALUES (:c,'x@acme.com','h','employee')"), {"c": str(cid)})


def test_compliance_reads_monitor_and_writes_access_audit(client, migrate_engine, app_engine):
    cid = make_company(migrate_engine, "Acme")
    emp = make_employee(migrate_engine, cid, "E1")
    make_user(migrate_engine, cid, "compliance@acme.com", "compliance_officer")
    with migrate_engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO employee_monitor_attributes (company_id, employee_id) "
            "VALUES (:c, :e)"), {"c": str(cid), "e": str(emp)})

    access = access_for(client, "compliance@acme.com")
    r = client.get("/api/v1/compliance/monitor-attributes/%s" % emp, headers=bearer(access))
    assert r.status_code == 200
    assert len(r.json()) == 1

    # The sensitive read was logged to access_audit.
    with migrate_engine.begin() as conn:
        n = conn.execute(text(
            "SELECT count(*) FROM access_audit WHERE access_context = 'compliance'")).scalar()
    assert n >= 1


def test_admin_cannot_read_monitor_attributes(client, migrate_engine):
    """company_admin is orthogonal to compliance: denied at the permission gate."""
    cid = make_company(migrate_engine, "Acme")
    emp = make_employee(migrate_engine, cid, "E1")
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    access = access_for(client, "admin@acme.com")
    r = client.get("/api/v1/compliance/monitor-attributes/%s" % emp, headers=bearer(access))
    assert r.status_code == 403


def test_employee_token_carries_ownership_claim(client, migrate_engine):
    """Ownership plumbing: the employee's user maps to an employee_id in the token."""
    cid = make_company(migrate_engine, "Acme")
    emp = make_employee(migrate_engine, cid, "E1")
    make_user(migrate_engine, cid, "worker@acme.com", "employee", employee_id=emp)
    access = access_for(client, "worker@acme.com")
    claims = tokens.verify(access, expected_type=tokens.ACCESS)
    assert claims["emp"] == str(emp)


def test_tampered_access_token_rejected(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    access = access_for(client, "boss@acme.com")
    head, payload, sig = access.split(".")
    forged = ".".join([head, payload, sig[:-2] + ("aa" if sig[-2:] != "aa" else "bb")])
    assert client.get("/api/v1/auth/me", headers=bearer(forged)).status_code == 401
