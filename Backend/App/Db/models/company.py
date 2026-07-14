"""Global (non-tenant-scoped) tables: companies and model_versions."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Numeric, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import ModelKind, ModelStatus
from App.Db.base import Base, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


class Company(UUIDPk, Timestamps, Base):
    """A tenant. This table IS the tenant boundary; RLS on child tables keys off
    its id. A row is visible to its own tenant and to super_admin/compliance."""

    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[Optional[str]] = mapped_column(String(120))
    size_band: Mapped[Optional[str]] = mapped_column(String(60))
    payroll_cycle: Mapped[Optional[str]] = mapped_column(String(40))
    employer_financial_health_flag: Mapped[Optional[str]] = mapped_column(String(40))
    # data-spec §9 additions (employer-level, CONTEXT features consumed later):
    historical_default_rate: Mapped[Optional[float]] = mapped_column(Numeric(6, 4))


class ModelVersion(UUIDPk, Timestamps, Base):
    """Global model registry, shared across tenants.

    A heuristic v0 row (kind=heuristic, status=active) is seeded in 0004 so every
    recommendation references a real model version before any training exists.
    ``company_id`` is nullable: null => global model; set => future per-company
    calibration. Deliberately NOT RLS-scoped (models are shared infrastructure)."""

    __tablename__ = "model_versions"

    version_label: Mapped[str] = mapped_column(String(120), nullable=False)
    model_kind: Mapped[ModelKind] = mapped_column(
        pg_enum(ModelKind, "model_kind"), nullable=False
    )
    status: Mapped[ModelStatus] = mapped_column(
        pg_enum(ModelStatus, "model_status"), nullable=False
    )
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    trained_at: Mapped[Optional[datetime.datetime]] = mapped_column()
    training_data_snapshot_ref: Mapped[Optional[str]] = mapped_column(String(512))
    metrics_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    artifact_uri: Mapped[Optional[str]] = mapped_column(String(512))
    feature_lib_version: Mapped[Optional[str]] = mapped_column(String(60))
