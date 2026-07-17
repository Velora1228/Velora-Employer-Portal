"""Users / login identities."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import UserRole
from App.Db.base import Base, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


class User(UUIDPk, Timestamps, Base):
    """A person who can authenticate.

    Deviation from the docs (explained): ``company_id`` is NULLABLE here — the
    backend doc implies every user has a company, but ``super_admin`` is a
    platform-level role that belongs to no tenant. A CHECK enforces that every
    non-super_admin user has a company. RLS on this table also allows a narrow
    ``app.auth_lookup`` context so the M2 login path can resolve email -> tenant
    before the tenant context is known.
    """

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role = 'super_admin' OR company_id IS NOT NULL",
            name="non_super_admin_has_company",
        ),
    )

    # Nullable for super_admin only (guarded by the CHECK above).
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), index=True
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"), nullable=False)
    employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    # Added for the approved auth decisions (forced first-login reset + MFA):
    must_reset_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    mfa_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    # Encrypted at rest (Fernet) in M2 — never store the raw TOTP secret.
    mfa_secret: Mapped[Optional[str]] = mapped_column(String(256))
    mfa_enrolled_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    password_changed_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    last_login_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    # M2 auth: brute-force lockout + a monotonic counter for instant global
    # revocation (bumped on password change / role change / logout-all; access
    # tokens carrying a lower `tv` are rejected before their TTL expires).
    failed_login_count: Mapped[int] = mapped_column(
        nullable=False, server_default=text("0")
    )
    locked_until: Mapped[Optional[datetime.datetime]] = mapped_column()
    token_version: Mapped[int] = mapped_column(nullable=False, server_default=text("0"))
