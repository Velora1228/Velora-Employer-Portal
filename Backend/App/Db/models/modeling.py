"""Global modelling artifacts (M6): label definitions, and — in later phases —
training datasets and model evaluations.

Like ``model_versions`` these are platform-global (NOT tenant-scoped): a label
definition or a training dataset is a modelling decision applied uniformly across
tenants, so labels and models are comparable. Writes are super_admin operations
(RLS write-guard + permission), reads are open."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Db.base import Base, Timestamps, UUIDPk


class LabelDefinition(UUIDPk, Timestamps, Base):
    """A versioned, config-not-code definition of good/bad repayment outcomes.

    Exactly one row is ``is_active`` (enforced by a partial unique index). Publishing
    a new definition retires the incumbent and activates the new version — the same
    single-active-per-scope pattern as the model registry. Immutable once written;
    a change is a new version, never an edit."""

    __tablename__ = "label_definitions"

    version: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
