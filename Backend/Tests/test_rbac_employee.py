"""Unit tests for the M3 employee-permission additions to the RBAC map."""
from App.Core.enums import UserRole
from App.Core.rbac import Permission, permissions_for


def test_hr_manager_can_write_and_import_not_manage():
    perms = permissions_for(UserRole.HR_MANAGER)
    assert Permission.EMPLOYEE_WRITE in perms
    assert Permission.EMPLOYEE_IMPORT in perms
    assert Permission.EMPLOYEE_MANAGE not in perms  # lifecycle is admin-only


def test_company_admin_has_full_employee_control():
    perms = permissions_for(UserRole.COMPANY_ADMIN)
    for p in (Permission.EMPLOYEE_READ, Permission.EMPLOYEE_WRITE,
              Permission.EMPLOYEE_IMPORT, Permission.EMPLOYEE_MANAGE):
        assert p in perms


def test_read_only_roles_cannot_write():
    for role in (UserRole.FINANCE_OFFICER, UserRole.COMPLIANCE_OFFICER):
        perms = permissions_for(role)
        assert Permission.EMPLOYEE_READ in perms
        assert Permission.EMPLOYEE_WRITE not in perms


def test_employee_role_has_read_only():
    perms = permissions_for(UserRole.EMPLOYEE)
    assert Permission.EMPLOYEE_READ in perms  # narrowed to own record in service
    assert Permission.EMPLOYEE_WRITE not in perms
    assert Permission.EMPLOYEE_MANAGE not in perms
