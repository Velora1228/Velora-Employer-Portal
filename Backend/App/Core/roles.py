"""Canonical role registry — the SINGLE source of truth for roles.

Everything about a role lives in one ``RoleDefinition`` here: its identifier,
display label, description, scope, the permissions it grants, and (via
``can_assign``) who may assign it. RBAC (`rbac.py`) and the `/users/roles`
endpoint both DERIVE from this module — there is no parallel mapping. Adding a
future role means adding one ``RoleDefinition`` entry; nothing else changes.

Permissions are kept as string constants (not a PG enum) so adding one never
forces a DB migration. Roles are deliberately NOT a linear hierarchy:
``compliance_officer`` is orthogonal — the only non-super role granted
``MONITOR_READ`` (protected characteristics), which even ``company_admin`` must
not hold (mirrors the M1 RLS ``monitor_read`` policy).
"""
from dataclasses import dataclass
from enum import Enum
from typing import Dict, FrozenSet, Optional, Tuple

from App.Core.enums import UserRole


class Permission:
    """Stable permission identifiers."""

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
    MODEL_READ = "model:read"
    MODEL_MANAGE = "model:manage"
    EMPLOYEE_READ = "employee:read"
    EMPLOYEE_WRITE = "employee:write"
    EMPLOYEE_IMPORT = "employee:import"
    EMPLOYEE_MANAGE = "employee:manage"
    REPAYMENT_RECORD = "repayment:record"
    REPAYMENT_ADJUST = "repayment:adjust"
    OPS_RUN = "ops:run"
    PORTFOLIO_READ = "portfolio:read"
    OUTCOME_READ = "outcome:read"
    LABEL_MANAGE = "label:manage"
    DATASET_MANAGE = "dataset:manage"
    TRAINING_RUN = "training:run"


ALL_PERMISSIONS: FrozenSet[str] = frozenset(
    v for k, v in vars(Permission).items() if not k.startswith("_") and isinstance(v, str)
)

# access_context required to exercise a permission (drives the RLS GUC).
PERMISSION_ACCESS_CONTEXT: Dict[str, str] = {
    Permission.MONITOR_READ: "compliance",
}


class RoleScope(str, Enum):
    """Where a role operates. Platform roles span all companies (no tenant);
    tenant roles are bound to a single company."""

    TENANT = "tenant"
    PLATFORM = "platform"


@dataclass(frozen=True)
class RoleDefinition:
    value: UserRole
    label: str
    description: str
    scope: RoleScope
    permissions: FrozenSet[str]


# ---- The canonical registry -------------------------------------------------
ROLE_DEFINITIONS: Dict[UserRole, RoleDefinition] = {
    UserRole.EMPLOYEE: RoleDefinition(
        UserRole.EMPLOYEE, "Employee",
        "Requests advances and views their own recommendations and record.",
        RoleScope.TENANT,
        frozenset({
            Permission.REQUEST_CREATE, Permission.REQUEST_READ,
            Permission.RECOMMENDATION_READ, Permission.EMPLOYEE_READ,
        }),
    ),
    UserRole.HR_MANAGER: RoleDefinition(
        UserRole.HR_MANAGER, "HR manager",
        "Manages the employee roster and submits advance requests.",
        RoleScope.TENANT,
        frozenset({
            Permission.USER_READ, Permission.REQUEST_CREATE, Permission.REQUEST_READ,
            Permission.RECOMMENDATION_READ, Permission.POLICY_READ,
            Permission.EMPLOYEE_READ, Permission.EMPLOYEE_WRITE,
            Permission.EMPLOYEE_IMPORT, Permission.PORTFOLIO_READ,
        }),
    ),
    UserRole.FINANCE_OFFICER: RoleDefinition(
        UserRole.FINANCE_OFFICER, "Finance officer",
        "Reviews requests, decides advances, and records repayments.",
        RoleScope.TENANT,
        frozenset({
            Permission.REQUEST_READ, Permission.REQUEST_DECIDE,
            Permission.RECOMMENDATION_READ, Permission.POLICY_READ,
            Permission.EMPLOYEE_READ, Permission.REPAYMENT_RECORD,
            Permission.PORTFOLIO_READ,
        }),
    ),
    UserRole.COMPANY_ADMIN: RoleDefinition(
        UserRole.COMPANY_ADMIN, "Company administrator",
        "Full administrator for the company — users, policy, roster, and finance.",
        RoleScope.TENANT,
        frozenset({
            Permission.USER_READ, Permission.USER_MANAGE, Permission.REQUEST_READ,
            Permission.RECOMMENDATION_READ, Permission.POLICY_READ,
            Permission.POLICY_MANAGE, Permission.AUDIT_READ, Permission.EMPLOYEE_READ,
            Permission.EMPLOYEE_WRITE, Permission.EMPLOYEE_IMPORT,
            Permission.EMPLOYEE_MANAGE, Permission.REPAYMENT_RECORD,
            Permission.REPAYMENT_ADJUST, Permission.PORTFOLIO_READ,
        }),
    ),
    UserRole.COMPLIANCE_OFFICER: RoleDefinition(
        UserRole.COMPLIANCE_OFFICER, "Compliance officer",
        "Independent oversight — protected-attribute monitoring, audit, and model transparency.",
        RoleScope.TENANT,
        frozenset({
            Permission.REQUEST_READ, Permission.RECOMMENDATION_READ,
            Permission.POLICY_READ, Permission.MONITOR_READ, Permission.AUDIT_READ,
            Permission.EMPLOYEE_READ, Permission.MODEL_READ, Permission.OUTCOME_READ,
            Permission.PORTFOLIO_READ,
        }),
    ),
    UserRole.SUPER_ADMIN: RoleDefinition(
        UserRole.SUPER_ADMIN, "Super administrator",
        "Platform-wide administrator across all companies.",
        RoleScope.PLATFORM,
        ALL_PERMISSIONS,
    ),
}

# ---- Derivations (RBAC + endpoints consume these; no parallel maps) ---------
ROLE_PERMISSIONS: Dict[UserRole, FrozenSet[str]] = {
    role: d.permissions for role, d in ROLE_DEFINITIONS.items()
}


def permissions_for(role: UserRole) -> FrozenSet[str]:
    return ROLE_PERMISSIONS.get(role, frozenset())


def access_context_for(permission: str) -> str:
    return PERMISSION_ACCESS_CONTEXT.get(permission, "")


def can_assign(actor_role: UserRole, target_role: UserRole) -> Tuple[bool, Optional[str]]:
    """May ``actor_role`` assign ``target_role``? Returns (assignable, restriction).

    Rule (derived from scope + USER_MANAGE, so new roles need no change here):
      · the actor must hold USER_MANAGE;
      · platform-scoped roles are assignable only by a super_admin;
      · tenant-scoped roles are assignable by any USER_MANAGE holder (a
        company_admin may assign compliance_officer — assigning a role is an
        admin duty distinct from holding its permissions; the act is audited).
    """
    if Permission.USER_MANAGE not in permissions_for(actor_role):
        return False, "You do not have permission to manage users."
    target = ROLE_DEFINITIONS[target_role]
    if target.scope is RoleScope.PLATFORM and actor_role is not UserRole.SUPER_ADMIN:
        return False, "Platform roles are assignable only by a platform administrator."
    return True, None
