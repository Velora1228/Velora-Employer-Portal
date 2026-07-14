"""Append-only audit trails.

Two tables on purpose:
* ``audit_logs`` — heavy, state-change record (before/after) written in the same
  transaction as every mutation.
* ``access_audit`` — lightweight record of *reads* of sensitive data (banking,
  monitor, salary), which regulators expect logged separately (review item G).

Both are made physically append-only by BEFORE UPDATE/DELETE triggers created in
migration 0003.
"""
import uuid
from typing import Optional

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import AuditAction
from App.Db.base import Base, TenantScoped, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


class AuditLog(UUIDPk, TenantScoped, Timestamps, Base):
    __tablename__ = "audit_logs"

    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    action_type: Mapped[AuditAction] = mapped_column(
        pg_enum(AuditAction, "audit_action"), nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    before_state_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    after_state_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    model_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL")
    )
    request_context: Mapped[Optional[dict]] = mapped_column(JSONB)


class AccessAudit(UUIDPk, TenantScoped, Timestamps, Base):
    __tablename__ = "access_audit"

    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    accessed_entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    accessed_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    sensitive_categories: Mapped[Optional[list]] = mapped_column(ARRAY(String))
    access_context: Mapped[Optional[str]] = mapped_column(String(80))
