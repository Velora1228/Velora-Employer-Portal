"""Unit tests for the RBAC permission map (no DB, no HTTP)."""
from App.Core.enums import UserRole
from App.Core.rbac import (
    ALL_PERMISSIONS,
    Permission,
    ROLE_PERMISSIONS,
    access_context_for,
    permissions_for,
)


def test_every_role_has_a_mapping():
    for role in UserRole:
        assert role in ROLE_PERMISSIONS


def test_super_admin_has_all_permissions():
    assert permissions_for(UserRole.SUPER_ADMIN) == ALL_PERMISSIONS


def test_only_compliance_and_super_have_monitor_read():
    holders = {r for r in UserRole if Permission.MONITOR_READ in permissions_for(r)}
    assert holders == {UserRole.COMPLIANCE_OFFICER, UserRole.SUPER_ADMIN}


def test_company_admin_cannot_read_monitor_attributes():
    # The orthogonality guarantee: admin != compliance.
    assert Permission.MONITOR_READ not in permissions_for(UserRole.COMPANY_ADMIN)


def test_employee_cannot_manage_users_or_decide():
    perms = permissions_for(UserRole.EMPLOYEE)
    assert Permission.USER_MANAGE not in perms
    assert Permission.REQUEST_DECIDE not in perms


def test_monitor_read_requires_compliance_access_context():
    assert access_context_for(Permission.MONITOR_READ) == "compliance"
    assert access_context_for(Permission.USER_READ) == ""


def test_all_mapped_permissions_are_in_catalog():
    for role in UserRole:
        assert permissions_for(role) <= ALL_PERMISSIONS
