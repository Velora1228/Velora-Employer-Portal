"""User administration (create/invite, list, update, deactivate, admin-reset).

All queries run in the caller's tenant-scoped session, so RLS confines them to
the caller's company automatically — a ``company_admin`` physically cannot read
or mutate another tenant's users. ``super_admin`` may target a specific company
explicitly.

Role-assignment guard: only ``super_admin`` may create or grant the
``super_admin`` role; everyone else is limited to tenant roles.
"""
import datetime
import secrets
import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.config import settings
from App.Core.context import Principal
from App.Core.enums import AuditAction, UserRole
from App.Core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from App.Core.security import hash_password, sha256_hex
from App.Db.models import PasswordResetToken, RefreshToken, User
from App.Services import audit_service
from App.Services.notifier import get_notifier


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _resolve_company(principal: Principal, company_id: Optional[uuid.UUID]) -> Optional[uuid.UUID]:
    if principal.is_super_admin:
        return company_id  # may be None only when creating another super_admin
    return principal.company_id


def _issue_invite(db: Session, user: User, purpose: str) -> None:
    """Create a reset/invite token and hand it to the notifier."""
    raw = secrets.token_urlsafe(48)
    db.add(PasswordResetToken(
        user_id=user.id, company_id=user.company_id, token_hash=sha256_hex(raw),
        purpose=purpose,
        expires_at=_now() + datetime.timedelta(seconds=settings.reset_token_ttl),
    ))
    # DESIGN NOTE: both first-time invites (create_user, purpose="invite") and
    # admin-forced resets (admin_reset_password, purpose="admin_reset") route
    # through send_invite(), so today they deliver the same message. When a real
    # email provider replaces LoggingNotifier, review whether admin resets and
    # first-time invitations should share one template or diverge. If they should
    # differ, branch here in the notification layer (e.g. on `purpose`) — NOT in
    # the frontend, which intentionally exposes a single neutral "Reset password"
    # action because the backend behavior is currently identical.
    get_notifier().send_invite(user.email, raw)


def _revoke_sessions(db: Session, user_id: uuid.UUID) -> None:
    rows = db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
    ).scalars().all()
    for row in rows:
        row.revoked_at = _now()


def _guard_self_deactivation(principal: Principal, target: User) -> None:
    """A user may not deactivate their own account (footgun / lockout)."""
    if target.id == principal.user_id:
        raise ValidationError("You cannot deactivate your own account.")


def _guard_super_admin_floor(
    db: Session,
    target: User,
    *,
    deactivating: bool,
    new_role: Optional[UserRole],
) -> None:
    """Refuse to remove the LAST active super_admin — via deactivation or via
    demotion to a tenant role — since that leaves the platform with zero super
    admins and is UI-irrecoverable.

    Correctness under concurrency: the active-super set is read FOR UPDATE, so
    two concurrent deactivations/demotions serialize rather than both observing a
    stale count and dropping the floor to zero. (Business rule lives in the
    service, matching the codebase convention; a DB trigger would be a heavier,
    divergent alternative — deferred unless real concurrency demands it.)
    """
    currently_active_super = target.role == UserRole.SUPER_ADMIN and target.is_active
    if not currently_active_super:
        return
    removes_super = deactivating or (new_role is not None and new_role != UserRole.SUPER_ADMIN)
    if not removes_super:
        return
    active_super_ids = set(db.execute(
        select(User.id)
        .where(User.role == UserRole.SUPER_ADMIN, User.is_active.is_(True))
        .with_for_update()
    ).scalars().all())
    active_super_ids.discard(target.id)
    if not active_super_ids:
        raise ValidationError(
            "Cannot deactivate or demote the last active super administrator."
        )


def create_user(
    db: Session,
    principal: Principal,
    *,
    email: str,
    role: UserRole,
    employee_id: Optional[uuid.UUID] = None,
    company_id: Optional[uuid.UUID] = None,
) -> User:
    """Create a user in a force-reset state and send an invite token."""
    if role == UserRole.SUPER_ADMIN and not principal.is_super_admin:
        raise PermissionDenied("only a super_admin may create a super_admin")

    target_company = _resolve_company(principal, company_id)
    if role != UserRole.SUPER_ADMIN and target_company is None:
        raise ValidationError("company_id is required for a tenant user")

    existing = db.execute(
        select(User).where(User.email == email.strip().lower())
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("a user with that email already exists")

    user = User(
        company_id=target_company,
        email=email.strip().lower(),
        # Unusable random password; the invite flow forces the user to set one.
        password_hash=hash_password(secrets.token_urlsafe(32)),
        role=role,
        employee_id=employee_id,
        is_active=True,
        must_reset_password=True,
    )
    db.add(user)
    db.flush()
    _issue_invite(db, user, purpose="invite")
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=principal.user_id,
        action=AuditAction.CREATE, entity_type="user", entity_id=user.id,
        detail={"event": "user_created", "role": role.value},
    )
    return user


def list_users(db: Session) -> List[User]:
    return db.execute(select(User).order_by(User.email)).scalars().all()


def get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if user is None:
        raise NotFoundError("user not found")
    return user


def update_user(
    db: Session,
    principal: Principal,
    user_id: uuid.UUID,
    *,
    role: Optional[UserRole] = None,
    is_active: Optional[bool] = None,
) -> User:
    user = get_user(db, user_id)
    old_role = user.role
    role_changing = role is not None and role != old_role

    # ---- Safety invariants (checked against current state, before mutating) ----
    if is_active is False:
        _guard_self_deactivation(principal, user)
    if role_changing and (role == UserRole.SUPER_ADMIN or old_role == UserRole.SUPER_ADMIN):
        # Crossing the super_admin boundary would require company (re)assignment
        # (a tenant role needs a company per ck_users_non_super_admin_has_company;
        # a super has none) and is a platform operation, out of scope for this
        # console. Reject cleanly (a bare attempt would otherwise hit the DB CHECK
        # as a 500). Super provisioning happens via create_user.
        raise ValidationError(
            "Changing a user to or from super administrator isn't supported here."
        )
    _guard_super_admin_floor(db, user, deactivating=(is_active is False), new_role=role)

    # A role change is a security event: bump token_version (rejects outstanding
    # ACCESS tokens on their next request, per Api/Deps.py) AND revoke refresh
    # tokens, so every active session is terminated and the user must re-auth
    # under the new role — consistent with deactivate / password-reset.
    event: dict = {"event": "user_updated"}
    if role_changing:
        user.role = role
        user.token_version = (user.token_version or 0) + 1
        _revoke_sessions(db, user.id)
        event = {"event": "user_role_changed", "from": old_role.value, "to": role.value}
    if is_active is not None:
        user.is_active = is_active
        if not is_active:
            user.token_version = (user.token_version or 0) + 1
            _revoke_sessions(db, user.id)
            if not role_changing:
                event = {"event": "user_deactivated"}
        elif not role_changing:
            event = {"event": "user_reactivated"}
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=principal.user_id,
        action=AuditAction.UPDATE, entity_type="user", entity_id=user.id,
        detail=event,
    )
    return user


def admin_reset_password(db: Session, principal: Principal, user_id: uuid.UUID) -> None:
    """Force a password reset on a user's next login and send an invite token."""
    user = get_user(db, user_id)
    user.must_reset_password = True
    user.token_version = (user.token_version or 0) + 1
    _revoke_sessions(db, user.id)
    _issue_invite(db, user, purpose="admin_reset")
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=principal.user_id,
        action=AuditAction.UPDATE, entity_type="user", entity_id=user.id,
        detail={"event": "admin_password_reset"},
    )


def deactivate_user(db: Session, principal: Principal, user_id: uuid.UUID) -> None:
    user = get_user(db, user_id)
    _guard_self_deactivation(principal, user)
    _guard_super_admin_floor(db, user, deactivating=True, new_role=None)
    user.is_active = False
    user.token_version = (user.token_version or 0) + 1
    _revoke_sessions(db, user.id)
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=principal.user_id,
        action=AuditAction.UPDATE, entity_type="user", entity_id=user.id,
        detail={"event": "user_deactivated"},
    )
