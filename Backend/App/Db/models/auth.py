"""Auth-support tables: rotating refresh tokens, reset tokens, MFA recovery codes.

Design notes:
* ``company_id`` is NULLABLE here (unlike the ``TenantScoped`` mixin) because
  ``super_admin`` belongs to no tenant — mirroring the ``users`` table. RLS still
  scopes tenant rows; super_admin rows are covered by the ``is_super_admin``
  predicate. So these models do NOT use ``TenantScoped``.
* Only opaque *hashes* of secrets are stored (``token_hash`` / ``code_hash``),
  never the raw values.
* ``refresh_tokens`` and ``password_reset_tokens`` get a narrow ``auth_lookup``
  SELECT RLS exception (migration 0005) so they can be resolved by hash before a
  tenant context exists — exactly mirroring the M1 ``users_auth_lookup`` policy.
"""
import datetime
import uuid
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Db.base import Base, Timestamps, UUIDPk


class RefreshToken(UUIDPk, Timestamps, Base):
    """A rotating refresh token. One row per issuance; rotation chains via
    ``family_id`` + ``replaced_by_id`` so token reuse can be detected and the
    whole family revoked."""

    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    expires_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    absolute_expires_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    revoked_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("refresh_tokens.id", ondelete="SET NULL")
    )
    user_agent: Mapped[Optional[str]] = mapped_column(String(400))
    ip: Mapped[Optional[str]] = mapped_column(String(45))


class PasswordResetToken(UUIDPk, Timestamps, Base):
    """Single-use, short-TTL password-reset token (self-service or admin)."""

    __tablename__ = "password_reset_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, server_default=text("'forgot'"))
    expires_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True))


class MfaRecoveryCode(UUIDPk, Timestamps, Base):
    """A one-time MFA recovery code, stored hashed."""

    __tablename__ = "mfa_recovery_codes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    used_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True))
