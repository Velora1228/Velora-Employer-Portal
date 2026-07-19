"""Global modelling artifacts (M6): label definitions, and — in later phases —
training datasets and model evaluations.

Like ``model_versions`` these are platform-global (NOT tenant-scoped): a label
definition or a training dataset is a modelling decision applied uniformly across
tenants, so labels and models are comparable. Writes are super_admin operations
(RLS write-guard + permission), reads are open."""
import datetime
import uuid
from typing import Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from App.Core.enums import LabelOutcome
from App.Db.base import Base, Timestamps, UUIDPk
from App.Db.models._types import pg_enum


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


class TrainingDataset(UUIDPk, Timestamps, Base):
    """An immutable, content-hashed training-set manifest.

    A dataset pins exactly which labeled recommendations are included, which
    feature-lib and label-definition versions they use, and an out-of-time split
    (decisions before ``split_at`` train; on/after validate). ``content_hash`` makes
    a dataset re-derivable and tamper-evident; a trained model's
    ``training_data_snapshot_ref`` points at a dataset id, so every model is exactly
    reproducible. Global (spans tenants for a global model); sealed = immutable."""

    __tablename__ = "training_datasets"

    dataset_label: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    feature_lib_version: Mapped[Optional[str]] = mapped_column(String(60))
    label_definition_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("label_definitions.id", ondelete="RESTRICT"), nullable=False
    )
    label_definition_version: Mapped[int] = mapped_column(Integer, nullable=False)
    filter_spec_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    split_strategy: Mapped[str] = mapped_column(String(40), nullable=False,
                                                default="out_of_time")
    split_at: Mapped[Optional[datetime.date]] = mapped_column(Date)
    n_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_train: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_validation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_good: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_bad: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    class_balance: Mapped[Optional[float]] = mapped_column(Numeric(6, 4))
    content_hash: Mapped[Optional[str]] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="sealed")
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))


class TrainingDatasetMember(UUIDPk, Timestamps, Base):
    """One frozen row of a dataset: the exact recommendation, its label snapshot,
    its frozen feature snapshot, and its train/validation split assignment. Makes
    the dataset fully reproducible down to the feature vector used."""

    __tablename__ = "training_dataset_members"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("training_datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False
    )
    split: Mapped[str] = mapped_column(String(20), nullable=False)  # train | validation
    label_outcome: Mapped[LabelOutcome] = mapped_column(
        pg_enum(LabelOutcome, "label_outcome"), nullable=False
    )
    label_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("outcome_labels.id", ondelete="CASCADE"), nullable=False
    )
    feature_snapshot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recommendation_features.id", ondelete="CASCADE"), nullable=False
    )


class ModelEvaluation(UUIDPk, Timestamps, Base):
    """An immutable out-of-time evaluation of a model against a dataset's
    validation split, comparing it to the incumbent champion.

    This is the mandatory artifact behind a gated promotion: the registry refuses
    to promote a *loop-trained* model unless a ``passed_gate`` evaluation exists for
    it. Global and append-only (grant withholds UPDATE/DELETE)."""

    __tablename__ = "model_evaluations"

    model_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("training_datasets.id", ondelete="RESTRICT"), nullable=False
    )
    baseline_model_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL")
    )
    split: Mapped[str] = mapped_column(String(20), nullable=False, default="validation")
    metrics_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    comparison_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    verdict: Mapped[str] = mapped_column(String(30), nullable=False)
    passed_gate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
