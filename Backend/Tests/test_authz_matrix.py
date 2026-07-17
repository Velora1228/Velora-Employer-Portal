"""RBAC enforcement at the HTTP boundary (per-role allow/deny)."""
import pytest

from Tests.conftest import access_for, bearer, make_company, make_user

ROLES = ["employee", "hr_manager", "finance_officer", "company_admin", "compliance_officer"]


@pytest.fixture
def company(migrate_engine):
    return make_company(migrate_engine, "Acme")


def _access(client, migrate_engine, company, role):
    email = "%s@acme.com" % role
    make_user(migrate_engine, company, email, role)
    return access_for(client, email)


# user:read holders (hr_manager, company_admin) may list; others get 403.
@pytest.mark.parametrize("role,allowed", [
    ("employee", False),
    ("hr_manager", True),
    ("finance_officer", False),
    ("company_admin", True),
    ("compliance_officer", False),
])
def test_list_users_permission(client, migrate_engine, company, role, allowed):
    access = _access(client, migrate_engine, company, role)
    r = client.get("/api/v1/users", headers=bearer(access))
    assert r.status_code == (200 if allowed else 403)


# user:manage is company_admin only among tenant roles.
@pytest.mark.parametrize("role,allowed", [
    ("employee", False),
    ("hr_manager", False),
    ("company_admin", True),
    ("compliance_officer", False),
])
def test_create_user_permission(client, migrate_engine, company, role, allowed):
    access = _access(client, migrate_engine, company, role)
    r = client.post("/api/v1/users", headers=bearer(access),
                    json={"email": "new@acme.com", "role": "employee"})
    assert (r.status_code == 201) == allowed
    if not allowed:
        assert r.status_code == 403


def test_non_super_cannot_create_super_admin(client, migrate_engine, company):
    access = _access(client, migrate_engine, company, "company_admin")
    r = client.post("/api/v1/users", headers=bearer(access),
                    json={"email": "root@acme.com", "role": "super_admin"})
    assert r.status_code == 403
