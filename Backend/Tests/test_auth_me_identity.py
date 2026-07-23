"""GET /auth/me employee-identity fields.

An employee login (linked to an employee record) must surface its own
``employee_id`` and roster handle so the employee portal can self-scope. Staff
and platform logins carry no employee link and must report both as null.
"""
from Tests.conftest import (
    access_for,
    bearer,
    make_company,
    make_employee,
    make_user,
)


def test_me_exposes_employee_identity_for_linked_login(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    emp_id = make_employee(migrate_engine, cid, external_id="AC-0007")
    make_user(migrate_engine, cid, "worker@acme.com", "employee", employee_id=emp_id)

    body = client.get(
        "/api/v1/auth/me", headers=bearer(access_for(client, "worker@acme.com"))
    ).json()

    assert body["role"] == "employee"
    assert body["employee_id"] == str(emp_id)
    assert body["employee_external_id"] == "AC-0007"


def test_me_reports_null_identity_for_unlinked_login(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")

    body = client.get(
        "/api/v1/auth/me", headers=bearer(access_for(client, "boss@acme.com"))
    ).json()

    assert body["employee_id"] is None
    assert body["employee_external_id"] is None
