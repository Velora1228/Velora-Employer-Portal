"""Authentication orchestration.

Owns the login → (mfa | reset | tokens) state machine, refresh-token rotation
with reuse detection, logout, and the password / MFA flows. Contains no HTTP
knowledge: routers translate the returned result objects into responses/cookies.

Session discipline:
* Pre-tenant lookups (login, refresh, forgot, reset) resolve identity/tokens in
  an ``auth_lookup`` session (RLS-confined to the narrow SELECT exceptions), then
  perform mutations in a normal tenant/super session.
* Endpoints that are already authenticated (change-password, mfa enroll/disable,
  logout-all) receive a tenant-scoped session from ``Api/Deps`` and a Principal.
"""
import datetime
import secrets
import uuid
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from App.Core import jwt as tokens
from App.Core import mfa
from App.Core.config import settings
from App.Core.context import Principal
from App.Core.enums import AuditAction, UserRole
from App.Core.errors import AccountLocked, AuthenticationError, ConflictError, InvalidToken
from App.Core import password_policy
from App.Core.ratelimit import lockout_delay
from App.Core.security import (
    dummy_verify,
    hash_password,
    needs_rehash,
    sha256_hex,
    verify_password,
)
from App.Db.models import MfaRecoveryCode, PasswordResetToken, RefreshToken, User
from App.Db.session import auth_lookup_session, tenant_session
from App.Services import audit_service
from App.Services.notifier import get_notifier

# ---- login outcome statuses -------------------------------------------------
AUTHENTICATED = "authenticated"
MFA_REQUIRED = "mfa_required"
RESET_REQUIRED = "password_reset_required"


@dataclass
class TokenPair:
    access_token: str
    refresh_token: str
    access_expires_in: int


@dataclass
class LoginResult:
    status: str
    tokens: Optional[TokenPair] = None
    challenge_token: Optional[str] = None  # mfa-pending or reset token


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _ctx_for(user: User) -> Tuple[Optional[uuid.UUID], bool]:
    """(company_id, is_super_admin) for opening a mutation session for this user."""
    is_super = user.role == UserRole.SUPER_ADMIN
    return (None if is_super else user.company_id), is_super


def _access_claims(user: User, amr: Tuple[str, ...]) -> dict:
    return {
        "company_id": str(user.company_id) if user.company_id else None,
        "role": user.role.value,
        "is_super": user.role == UserRole.SUPER_ADMIN,
        "tv": user.token_version,
        "emp": str(user.employee_id) if user.employee_id else None,
        "amr": list(amr),
    }


def _issue_tokens(
    db: Session,
    user: User,
    amr: Tuple[str, ...],
    *,
    user_agent: Optional[str] = None,
    ip: Optional[str] = None,
    family_id: Optional[uuid.UUID] = None,
    absolute_expires_at: Optional[datetime.datetime] = None,
) -> TokenPair:
    """Mint an access token and persist a fresh (rotating) refresh token row."""
    access = tokens.mint(
        str(user.id), tokens.ACCESS, settings.access_token_ttl, extra=_access_claims(user, amr)
    )
    raw_refresh = secrets.token_urlsafe(48)
    now = _now()
    row = RefreshToken(
        user_id=user.id,
        company_id=user.company_id,
        token_hash=sha256_hex(raw_refresh),
        family_id=family_id or uuid.uuid4(),
        expires_at=now + datetime.timedelta(seconds=settings.refresh_token_ttl),
        absolute_expires_at=absolute_expires_at
        or now + datetime.timedelta(seconds=settings.refresh_token_absolute_ttl),
        user_agent=(user_agent or "")[:400] or None,
        ip=(ip or "")[:45] or None,
    )
    db.add(row)
    return TokenPair(access, raw_refresh, settings.access_token_ttl)


def _load_user_by_id(db: Session, user_id: uuid.UUID) -> Optional[User]:
    return db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()


# ---- login ------------------------------------------------------------------
def login(
    email: str, password: str, *, user_agent: Optional[str] = None, ip: Optional[str] = None
) -> LoginResult:
    """Password authentication → tokens, or an MFA / forced-reset challenge."""
    with auth_lookup_session() as db:
        user = db.execute(
            select(User).where(func.lower(User.email) == email.strip().lower())
        ).scalar_one_or_none()
        # Snapshot fields we need after the lookup session closes.
        user_id = user.id if user else None

    # Anti-enumeration: unknown user costs the same as a wrong password.
    if user is None:
        dummy_verify(password)
        raise AuthenticationError("invalid email or password")

    company_id, is_super = _ctx_for(user)

    if not user.is_active:
        dummy_verify(password)
        raise AuthenticationError("invalid email or password")

    if user.locked_until and user.locked_until > _now():
        raise AccountLocked("account temporarily locked; try again later")

    if not verify_password(user.password_hash, password):
        _register_failure(company_id, is_super, user_id)
        raise AuthenticationError("invalid email or password")

    # Password OK — mutate under the user's tenant/super context.
    with tenant_session(company_id, is_super_admin=is_super) as db:
        user = _load_user_by_id(db, user_id)
        user.failed_login_count = 0
        user.locked_until = None
        user.last_login_at = _now()
        # Transparent Argon2 upgrade on successful login.
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        if user.must_reset_password:
            audit_service.record_event(
                db, company_id=company_id, actor_user_id=user.id, action=AuditAction.LOGIN,
                entity_type="user", entity_id=user.id, detail={"event": "reset_required"},
            )
            reset_token = tokens.mint(str(user.id), tokens.RESET, settings.reset_token_ttl)
            return LoginResult(RESET_REQUIRED, challenge_token=reset_token)

        if user.mfa_enabled:
            mfa_token = tokens.mint(
                str(user.id), tokens.MFA, settings.mfa_pending_ttl,
                extra={"company_id": str(user.company_id) if user.company_id else None,
                       "is_super": is_super},
            )
            audit_service.record_event(
                db, company_id=company_id, actor_user_id=user.id, action=AuditAction.LOGIN,
                entity_type="user", entity_id=user.id, detail={"event": "mfa_challenge"},
            )
            return LoginResult(MFA_REQUIRED, challenge_token=mfa_token)

        pair = _issue_tokens(db, user, ("pwd",), user_agent=user_agent, ip=ip)
        audit_service.record_event(
            db, company_id=company_id, actor_user_id=user.id, action=AuditAction.LOGIN,
            entity_type="user", entity_id=user.id, detail={"event": "login_success"},
        )
        return LoginResult(AUTHENTICATED, tokens=pair)


def _register_failure(
    company_id: Optional[uuid.UUID], is_super: bool, user_id: uuid.UUID
) -> None:
    """Increment failed-login counter and apply exponential lockout."""
    with tenant_session(company_id, is_super_admin=is_super) as db:
        user = _load_user_by_id(db, user_id)
        if user is None:
            return
        user.failed_login_count = (user.failed_login_count or 0) + 1
        if user.failed_login_count >= settings.login_max_failures:
            delay = lockout_delay(
                user.failed_login_count - settings.login_max_failures + 1,
                settings.lockout_base_seconds,
                settings.lockout_max_seconds,
            )
            user.locked_until = _now() + datetime.timedelta(seconds=delay)
        audit_service.record_event(
            db, company_id=company_id, actor_user_id=user.id, action=AuditAction.LOGIN,
            entity_type="user", entity_id=user.id,
            detail={"event": "login_failed", "failures": user.failed_login_count},
        )


# ---- MFA verify (completes login) -------------------------------------------
def verify_mfa(
    mfa_token: str, code: str, *, user_agent: Optional[str] = None, ip: Optional[str] = None
) -> TokenPair:
    claims = tokens.verify(mfa_token, expected_type=tokens.MFA)
    user_id = uuid.UUID(claims["sub"])
    is_super = bool(claims.get("is_super"))
    company_id = uuid.UUID(claims["company_id"]) if claims.get("company_id") else None

    with tenant_session(company_id, is_super_admin=is_super) as db:
        user = _load_user_by_id(db, user_id)
        if user is None or not user.mfa_enabled or not user.mfa_secret:
            raise AuthenticationError("mfa not available for this account")

        ok = mfa.verify_totp(mfa.decrypt_secret(user.mfa_secret), code)
        if not ok:
            ok = _consume_recovery_code(db, user, code)
        if not ok:
            audit_service.record_event(
                db, company_id=company_id, actor_user_id=user.id, action=AuditAction.LOGIN,
                entity_type="user", entity_id=user.id, detail={"event": "mfa_failed"},
            )
            raise AuthenticationError("invalid verification code")

        user.last_login_at = _now()
        pair = _issue_tokens(db, user, ("pwd", "otp"), user_agent=user_agent, ip=ip)
        audit_service.record_event(
            db, company_id=company_id, actor_user_id=user.id, action=AuditAction.LOGIN,
            entity_type="user", entity_id=user.id, detail={"event": "mfa_success"},
        )
        return pair


def _consume_recovery_code(db: Session, user: User, code: str) -> bool:
    rows = db.execute(
        select(MfaRecoveryCode).where(
            MfaRecoveryCode.user_id == user.id, MfaRecoveryCode.used_at.is_(None)
        )
    ).scalars().all()
    for row in rows:
        if mfa.verify_recovery_code(code, row.code_hash):
            row.used_at = _now()
            return True
    return False


# ---- refresh (rotation + reuse detection) -----------------------------------
def refresh(
    raw_refresh_token: str, *, user_agent: Optional[str] = None, ip: Optional[str] = None
) -> TokenPair:
    token_hash = sha256_hex(raw_refresh_token)
    with auth_lookup_session() as db:
        row = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()
        if row is None:
            raise InvalidToken("invalid refresh token")
        row_id, user_id, company_id = row.id, row.user_id, row.company_id
        family_id, absolute_exp = row.family_id, row.absolute_expires_at
        revoked_at, replaced_by, expires_at = row.revoked_at, row.replaced_by_id, row.expires_at

    is_super = company_id is None
    now = _now()

    # Reuse detection: a token that was already rotated or revoked is a theft
    # signal — revoke the entire family and refuse.
    if revoked_at is not None or replaced_by is not None:
        with tenant_session(company_id, is_super_admin=is_super) as db:
            _revoke_family(db, family_id)
            audit_service.record_event(
                db, company_id=company_id, actor_user_id=user_id, action=AuditAction.ACCESS,
                entity_type="refresh_token", entity_id=row_id,
                detail={"event": "refresh_reuse_detected", "family_id": str(family_id)},
            )
        raise InvalidToken("refresh token already used")

    if expires_at <= now or absolute_exp <= now:
        raise InvalidToken("refresh token expired")

    with tenant_session(company_id, is_super_admin=is_super) as db:
        user = _load_user_by_id(db, user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("account is not active")
        old = db.get(RefreshToken, row_id)
        pair = _issue_tokens(
            db, user, ("pwd",), user_agent=user_agent, ip=ip,
            family_id=family_id, absolute_expires_at=absolute_exp,
        )
        db.flush()  # assign the new row an id
        new_row = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == sha256_hex(pair.refresh_token))
        ).scalar_one()
        old.revoked_at = now
        old.replaced_by_id = new_row.id
        return pair


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    rows = db.execute(
        select(RefreshToken).where(
            RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)
        )
    ).scalars().all()
    for row in rows:
        row.revoked_at = _now()


# ---- logout -----------------------------------------------------------------
def logout(raw_refresh_token: Optional[str]) -> None:
    """Revoke the presented refresh token (single-session logout). Idempotent."""
    if not raw_refresh_token:
        return
    token_hash = sha256_hex(raw_refresh_token)
    with auth_lookup_session() as db:
        row = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()
        if row is None:
            return
        row_id, company_id = row.id, row.company_id
    is_super = company_id is None
    with tenant_session(company_id, is_super_admin=is_super) as db:
        row = db.get(RefreshToken, row_id)
        if row and row.revoked_at is None:
            row.revoked_at = _now()


def logout_all(db: Session, principal: Principal) -> None:
    """Revoke every session for the caller and bump token_version (kills access
    tokens too). Runs in the caller's authenticated tenant session."""
    user = _load_user_by_id(db, principal.user_id)
    if user is None:
        return
    user.token_version = (user.token_version or 0) + 1
    rows = db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
        )
    ).scalars().all()
    for row in rows:
        row.revoked_at = _now()
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=user.id, action=AuditAction.ACCESS,
        entity_type="user", entity_id=user.id, detail={"event": "logout_all"},
    )


# ---- password flows ---------------------------------------------------------
def _apply_new_password(db: Session, user: User, new_password: str) -> None:
    password_policy.validate(new_password, email=user.email)
    if password_policy.is_reuse(new_password, user.password_hash):
        raise ConflictError("new password must differ from the current one")
    user.password_hash = hash_password(new_password)
    user.password_changed_at = _now()
    user.must_reset_password = False
    user.token_version = (user.token_version or 0) + 1  # invalidate outstanding tokens
    # Revoke all refresh sessions on a password change.
    rows = db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
        )
    ).scalars().all()
    for row in rows:
        row.revoked_at = _now()


def change_password(db: Session, principal: Principal, current_password: str, new_password: str) -> None:
    """Authenticated self-service password change (requires the current password)."""
    user = _load_user_by_id(db, principal.user_id)
    if user is None or not verify_password(user.password_hash, current_password):
        raise AuthenticationError("current password is incorrect")
    _apply_new_password(db, user, new_password)
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=user.id, action=AuditAction.UPDATE,
        entity_type="user", entity_id=user.id, detail={"event": "password_changed"},
    )


def complete_forced_reset(
    reset_token: str, new_password: str, *, user_agent: Optional[str] = None, ip: Optional[str] = None
) -> TokenPair:
    """Finish a forced first-login reset (reset-token authorized) → full tokens."""
    claims = tokens.verify(reset_token, expected_type=tokens.RESET)
    user_id = uuid.UUID(claims["sub"])
    # Load in auth_lookup to discover the tenant, then mutate under it.
    with auth_lookup_session() as db:
        user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
        if user is None:
            raise InvalidToken("invalid reset token")
        company_id, is_super = _ctx_for(user)
    with tenant_session(company_id, is_super_admin=is_super) as db:
        user = _load_user_by_id(db, user_id)
        _apply_new_password(db, user, new_password)
        pair = _issue_tokens(db, user, ("pwd",), user_agent=user_agent, ip=ip)
        audit_service.record_event(
            db, company_id=company_id, actor_user_id=user.id, action=AuditAction.UPDATE,
            entity_type="user", entity_id=user.id, detail={"event": "forced_reset_completed"},
        )
        return pair


def forgot_password(email: str) -> None:
    """Begin self-service reset. Always succeeds (no user enumeration)."""
    with auth_lookup_session() as db:
        user = db.execute(
            select(User).where(func.lower(User.email) == email.strip().lower())
        ).scalar_one_or_none()
        if user is None:
            return
        user_id, company_id, is_super = user.id, *(_ctx_for(user))
        email_val = user.email
    raw = secrets.token_urlsafe(48)
    with tenant_session(company_id, is_super_admin=is_super) as db:
        db.add(PasswordResetToken(
            user_id=user_id, company_id=company_id, token_hash=sha256_hex(raw),
            purpose="forgot",
            expires_at=_now() + datetime.timedelta(seconds=settings.reset_token_ttl),
        ))
    get_notifier().send_password_reset(email_val, raw)


def reset_password(raw_reset_token: str, new_password: str) -> None:
    """Complete self-service reset using the emailed single-use token."""
    token_hash = sha256_hex(raw_reset_token)
    with auth_lookup_session() as db:
        row = db.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        ).scalar_one_or_none()
        if row is None:
            raise InvalidToken("invalid or expired reset token")
        row_id, user_id, company_id = row.id, row.user_id, row.company_id
        used_at, expires_at = row.used_at, row.expires_at
    if used_at is not None or expires_at <= _now():
        raise InvalidToken("invalid or expired reset token")
    is_super = company_id is None
    with tenant_session(company_id, is_super_admin=is_super) as db:
        row = db.get(PasswordResetToken, row_id)
        if row.used_at is not None:  # race guard
            raise InvalidToken("invalid or expired reset token")
        row.used_at = _now()
        user = _load_user_by_id(db, user_id)
        _apply_new_password(db, user, new_password)
        audit_service.record_event(
            db, company_id=company_id, actor_user_id=user.id, action=AuditAction.UPDATE,
            entity_type="user", entity_id=user.id, detail={"event": "password_reset"},
        )


# ---- MFA enrollment ---------------------------------------------------------
@dataclass
class MfaEnrollment:
    secret: str
    otpauth_uri: str


def mfa_enroll_start(db: Session, principal: Principal) -> MfaEnrollment:
    """Generate + store (encrypted) a TOTP secret; not active until verified."""
    user = _load_user_by_id(db, principal.user_id)
    if user.mfa_enabled:
        raise ConflictError("mfa is already enabled")
    secret = mfa.generate_secret()
    user.mfa_secret = mfa.encrypt_secret(secret)
    return MfaEnrollment(secret=secret, otpauth_uri=mfa.provisioning_uri(secret, user.email))


def mfa_enroll_verify(db: Session, principal: Principal, code: str) -> List[str]:
    """Activate MFA after proving a live code; returns one-time recovery codes."""
    user = _load_user_by_id(db, principal.user_id)
    if user.mfa_enabled:
        raise ConflictError("mfa is already enabled")
    if not user.mfa_secret or not mfa.verify_totp(mfa.decrypt_secret(user.mfa_secret), code):
        raise AuthenticationError("invalid verification code")
    user.mfa_enabled = True
    user.mfa_enrolled_at = _now()
    codes = mfa.generate_recovery_codes()
    for c in codes:
        db.add(MfaRecoveryCode(
            user_id=user.id, company_id=user.company_id, code_hash=mfa.hash_recovery_code(c)
        ))
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=user.id, action=AuditAction.UPDATE,
        entity_type="user", entity_id=user.id, detail={"event": "mfa_enrolled"},
    )
    return codes


def mfa_disable(db: Session, principal: Principal, password: str, code: str) -> None:
    """Disable MFA. Requires re-auth: current password AND a valid TOTP."""
    user = _load_user_by_id(db, principal.user_id)
    if not user.mfa_enabled:
        raise ConflictError("mfa is not enabled")
    if not verify_password(user.password_hash, password):
        raise AuthenticationError("current password is incorrect")
    if not user.mfa_secret or not mfa.verify_totp(mfa.decrypt_secret(user.mfa_secret), code):
        raise AuthenticationError("invalid verification code")
    user.mfa_enabled = False
    user.mfa_secret = None
    user.mfa_enrolled_at = None
    db.execute(
        MfaRecoveryCode.__table__.delete().where(MfaRecoveryCode.user_id == user.id)
    )
    audit_service.record_event(
        db, company_id=user.company_id, actor_user_id=user.id, action=AuditAction.UPDATE,
        entity_type="user", entity_id=user.id, detail={"event": "mfa_disabled"},
    )
