"""The verified security identity that flows through a request.

``Principal`` is the trusted result of authenticating an access token. Every
downstream layer (services, the RLS session bridge, ownership checks) reads from
it and never re-derives identity from raw request input. ``RequestContext`` adds
the per-request, server-decided extras: the ``access_context`` a route unlocks
and, for super_admin, an explicitly targeted tenant.

Keeping this in one dataclass is what lets authorization and tenancy stay in
lock-step — see ``Api/Deps.py``, the single place that builds these.
"""
import uuid
from dataclasses import dataclass, field
from typing import FrozenSet, Optional, Tuple

from App.Core.enums import UserRole


@dataclass(frozen=True)
class Principal:
    """A caller's authenticated identity, resolved from a verified access token."""

    user_id: uuid.UUID
    role: UserRole
    perms: FrozenSet[str]
    token_version: int
    company_id: Optional[uuid.UUID] = None      # None only for super_admin
    employee_id: Optional[uuid.UUID] = None      # set when the user maps to an employee
    is_super_admin: bool = False
    amr: Tuple[str, ...] = field(default_factory=tuple)  # e.g. ("pwd",) or ("pwd", "otp")
    jti: Optional[str] = None

    def has_perm(self, permission: str) -> bool:
        return self.is_super_admin or permission in self.perms

    @property
    def mfa_satisfied(self) -> bool:
        return "otp" in self.amr or "webauthn" in self.amr


@dataclass(frozen=True)
class RequestContext:
    """A Principal plus the server-decided context used to open the DB session."""

    principal: Principal
    # Non-empty only on routes explicitly designated compliance/bias-audit AND
    # only when the principal is authorized — never from client input.
    access_context: Optional[str] = None
    # super_admin acting on a specific tenant (audited); otherwise None.
    target_company_id: Optional[uuid.UUID] = None

    @property
    def effective_company_id(self) -> Optional[uuid.UUID]:
        """The company_id the RLS GUC should carry for this request."""
        if self.principal.is_super_admin and self.target_company_id is not None:
            return self.target_company_id
        return self.principal.company_id
