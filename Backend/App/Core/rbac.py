"""Role-based access control — the permission catalog and role->permission map.

Routes depend on *permissions* (via ``require`` in ``Api/Deps.py``), never on
role names, so authorization is auditable and testable in one place.

The canonical role registry now lives in ``App.Core.roles`` (it owns role
identifiers, labels, descriptions, scope, permissions, and assignment rules).
This module RE-EXPORTS the permission surface from there so existing importers
(``from App.Core.rbac import Permission / ROLE_PERMISSIONS / ...``) keep working
without maintaining any parallel mapping.
"""
from App.Core.roles import (  # noqa: F401  (re-exported public API)
    ALL_PERMISSIONS,
    PERMISSION_ACCESS_CONTEXT,
    Permission,
    ROLE_PERMISSIONS,
    access_context_for,
    permissions_for,
)

__all__ = [
    "Permission",
    "ALL_PERMISSIONS",
    "PERMISSION_ACCESS_CONTEXT",
    "ROLE_PERMISSIONS",
    "permissions_for",
    "access_context_for",
]
