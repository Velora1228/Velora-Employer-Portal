"""The security choke-point.

Every authenticated request resolves its identity and opens its database session
*here*, from one verified access token. Authorization (may this caller act?) and
tenancy (which rows will the database expose?) are decided together, from the
same ``Principal``, so they cannot drift apart:

1. Verify the access token (signature, ``iss``/``aud``/``exp``, ``typ=access``).
2. Open the request transaction as ``velora_app`` and apply the RLS GUCs from the
   token's *signed* claims — never from request bodies, query params, or headers.
   The ``access_context`` GUC (which unlocks protected-characteristic data) is
   set only for routes that declare a permission requiring it, and only for a
   caller who actually holds that permission.
3. Load the live user row to enforce ``is_active`` and ``token_version`` (instant
   revocation) — a stale token is rejected before its TTL.

Because the GUCs come only from verified claims, the M1 RLS guarantee holds on
live traffic.
"""
import uuid
from dataclasses import dataclass
from typing import Iterator, Optional

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core import jwt as tokens
from App.Core import rbac
from App.Core.context import Principal
from App.Core.enums import UserRole
from App.Core.errors import AuthenticationError, InvalidToken, PermissionDenied
from App.Db.models import User
from App.Db.session import SessionLocal, set_rls_context
from App.Services import audit_service


@dataclass
class Caller:
    """What a route handler receives: the verified principal + its request-scoped
    DB session (already in the correct RLS context)."""

    principal: Principal
    db: Session


def _bearer(request: Request) -> str:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AuthenticationError("missing or malformed Authorization header")
    return token.strip()


def _authenticate(
    request: Request, *, permission: Optional[str], audit_entity: Optional[str]
) -> Iterator[Caller]:
    """Shared dependency body: verify token, open RLS session, yield a Caller."""
    claims = tokens.verify(_bearer(request), expected_type=tokens.ACCESS)

    try:
        role = UserRole(claims["role"])
    except (KeyError, ValueError):
        raise InvalidToken("token is missing a valid role")
    company_id = uuid.UUID(claims["company_id"]) if claims.get("company_id") else None
    is_super = bool(claims.get("is_super"))
    perms = rbac.permissions_for(role)

    # Authorization decision (verb-level), before any DB work.
    if permission is not None and not (is_super or permission in perms):
        raise PermissionDenied("missing required permission: %s" % permission)

    # access_context is derived from the required permission — server-side only.
    access_context = rbac.access_context_for(permission) if permission else ""

    session = SessionLocal()
    session.begin()
    set_rls_context(
        session, company_id, is_super_admin=is_super,
        access_context=access_context or None,
    )
    try:
        user = session.execute(
            select(User).where(User.id == uuid.UUID(claims["sub"]))
        ).scalar_one_or_none()
        if user is None or not user.is_active:
            raise AuthenticationError("account is not active")
        if user.token_version != claims.get("tv"):
            raise InvalidToken("token has been revoked")

        principal = Principal(
            user_id=user.id,
            role=user.role,
            perms=frozenset(perms),
            token_version=user.token_version,
            company_id=user.company_id,
            employee_id=user.employee_id,
            is_super_admin=is_super,
            amr=tuple(claims.get("amr") or ()),
            jti=claims.get("jti"),
        )

        # Sensitive-context reads are logged to access_audit (M1 table).
        if access_context:
            audit_service.record_access(
                session, company_id=user.company_id, actor_user_id=user.id,
                accessed_entity_type=audit_entity or "protected_route",
                access_context=access_context,
            )

        yield Caller(principal=principal, db=session)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def require(permission: Optional[str] = None, *, audit_entity: Optional[str] = None):
    """Build a dependency that authenticates and (optionally) authorizes.

    Usage:
        caller: Caller = Depends(require())                       # any logged-in user
        caller: Caller = Depends(require(Permission.USER_MANAGE)) # + permission gate
    """

    def dependency(request: Request) -> Iterator[Caller]:
        yield from _authenticate(request, permission=permission, audit_entity=audit_entity)

    return dependency


def get_refresh_cookie(request: Request) -> Optional[str]:
    """Read the refresh token from its httpOnly cookie (name from config)."""
    from App.Core.config import settings

    return request.cookies.get(settings.refresh_cookie_name)
