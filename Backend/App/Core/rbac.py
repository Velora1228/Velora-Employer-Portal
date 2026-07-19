"""Role-based access control: the permission catalog and role->permission map.

This is the single source of truth for authorization. Routes depend on
*permissions* (via ``require_permission`` in ``Api/Deps.py``), never on role
names, so the policy is auditable and testable in one place and extends to
custom roles later without touching route code.

Roles are deliberately NOT a linear hierarchy. ``compliance_officer`` is
orthogonal: it is the only non-super role granted ``MONITOR_READ`` (protected
characteristics), which even ``company_admin`` must not hold — this mirrors the
M1 RLS ``monitor_read`` policy.
"""
from typing import Dict, FrozenSet

from App.Core.enums import UserRole


class Permission:
    """Stable permission identifiers (kept as constants, not an enum, so adding
    one never risks a DB migration the way a PG enum would)."""

    USER_READ = "user:read"
    USER_MANAGE = "user:manage"
    REQUEST_CREATE = "request:create"
    REQUEST_READ = "request:read"
    REQUEST_DECIDE = "request:decide"
    RECOMMENDATION_READ = "recommendation:read"
    POLICY_READ = "policy:read"
    POLICY_MANAGE = "policy:manage"
    MONITOR_READ = "monitor:read"          # unlocks employee_monitor_attributes
    AUDIT_READ = "audit:read"
    COMPANY_MANAGE = "company:manage"
    # M5 model platform. Managing the model registry is a platform (super_admin)
    # operation; compliance may read models/explanations for oversight.
    MODEL_READ = "model:read"
    MODEL_MANAGE = "model:manage"
    # M3 employee domain. The bare `employee` role holds EMPLOYEE_READ but is
    # narrowed to its own record in the service (ownership), never the roster.
    EMPLOYEE_READ = "employee:read"
    EMPLOYEE_WRITE = "employee:write"      # create / update
    EMPLOYEE_IMPORT = "employee:import"    # CSV bulk upsert
    EMPLOYEE_MANAGE = "employee:manage"    # deactivate / archive lifecycle
    # M6 outcome loop. Recording repayments is a finance operation; waiving /
    # writing off is a loss decision (separation of duties). Portfolio analytics
    # are for employers; label/dataset/training/ops are platform (super_admin)
    # operations; outcome & model-performance reads are compliance oversight.
    REPAYMENT_RECORD = "repayment:record"  # post / reverse payments
    REPAYMENT_ADJUST = "repayment:adjust"  # waive / write-off (loss decision)
    OPS_RUN = "ops:run"                    # trigger as-of recomputes (platform op)
    PORTFOLIO_READ = "portfolio:read"      # employer portfolio analytics
    OUTCOME_READ = "outcome:read"          # labels, coverage, model performance
    LABEL_MANAGE = "label:manage"          # publish label definitions (platform)
    DATASET_MANAGE = "dataset:manage"      # build training datasets (platform)
    TRAINING_RUN = "training:run"          # train / evaluate / calibrate (platform)


# The full catalog — used by super_admin and by tests to assert the map is total.
ALL_PERMISSIONS: FrozenSet[str] = frozenset(
    v for k, v in vars(Permission).items() if not k.startswith("_") and isinstance(v, str)
)

# access_context required to exercise a permission (drives the RLS GUC). Only
# MONITOR_READ needs a special context; everything else runs in plain tenant
# context. The value must be one the M1 monitor_read policy accepts.
PERMISSION_ACCESS_CONTEXT: Dict[str, str] = {
    Permission.MONITOR_READ: "compliance",
}

ROLE_PERMISSIONS: Dict[UserRole, FrozenSet[str]] = {
    UserRole.EMPLOYEE: frozenset(
        {
            Permission.REQUEST_CREATE,
            Permission.REQUEST_READ,
            Permission.RECOMMENDATION_READ,
            Permission.EMPLOYEE_READ,  # narrowed to own record in the service
        }
    ),
    UserRole.HR_MANAGER: frozenset(
        {
            Permission.USER_READ,
            Permission.REQUEST_CREATE,
            Permission.REQUEST_READ,
            Permission.RECOMMENDATION_READ,
            Permission.POLICY_READ,
            Permission.EMPLOYEE_READ,
            Permission.EMPLOYEE_WRITE,
            Permission.EMPLOYEE_IMPORT,
            Permission.PORTFOLIO_READ,
        }
    ),
    UserRole.FINANCE_OFFICER: frozenset(
        {
            Permission.REQUEST_READ,
            Permission.REQUEST_DECIDE,
            Permission.RECOMMENDATION_READ,
            Permission.POLICY_READ,
            Permission.EMPLOYEE_READ,
            Permission.REPAYMENT_RECORD,
            Permission.PORTFOLIO_READ,
        }
    ),
    UserRole.COMPANY_ADMIN: frozenset(
        {
            Permission.USER_READ,
            Permission.USER_MANAGE,
            Permission.REQUEST_READ,
            Permission.RECOMMENDATION_READ,
            Permission.POLICY_READ,
            Permission.POLICY_MANAGE,
            Permission.AUDIT_READ,
            Permission.EMPLOYEE_READ,
            Permission.EMPLOYEE_WRITE,
            Permission.EMPLOYEE_IMPORT,
            Permission.EMPLOYEE_MANAGE,
            Permission.REPAYMENT_RECORD,
            Permission.REPAYMENT_ADJUST,
            Permission.PORTFOLIO_READ,
        }
    ),
    UserRole.COMPLIANCE_OFFICER: frozenset(
        {
            Permission.REQUEST_READ,
            Permission.RECOMMENDATION_READ,
            Permission.POLICY_READ,
            Permission.MONITOR_READ,
            Permission.AUDIT_READ,
            Permission.EMPLOYEE_READ,
            Permission.MODEL_READ,
            Permission.OUTCOME_READ,
            Permission.PORTFOLIO_READ,
        }
    ),
    # super_admin holds every permission (platform role).
    UserRole.SUPER_ADMIN: ALL_PERMISSIONS,
}


def permissions_for(role: UserRole) -> FrozenSet[str]:
    return ROLE_PERMISSIONS.get(role, frozenset())


def access_context_for(permission: str) -> str:
    """The access_context a permission requires, or '' for plain tenant context."""
    return PERMISSION_ACCESS_CONTEXT.get(permission, "")
