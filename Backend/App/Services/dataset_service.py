"""Training-dataset builder: immutable, content-hashed manifests with an
out-of-time split.

``build`` joins the latest *mature* good/bad labels to their frozen feature
snapshots, assigns each row to train (decided before ``split_at``) or validation
(on/after), and seals a manifest that pins exactly those rows plus a content hash.
A trained model then references a dataset id, so it is exactly reproducible.

Out-of-time (not random) split is deliberate: credit outcomes leak through time,
so validating on *later* decisions is the only honest estimate of forward
performance. Runs as super_admin (spans tenants for a global model).
"""
import dataclasses
import datetime
import decimal
import hashlib
import uuid
from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import LabelOutcome
from App.Core.errors import NotFoundError, ValidationError
from App.Db.models import (
    OutcomeLabel,
    Recommendation,
    RecommendationFeatures,
    TrainingDataset,
    TrainingDatasetMember,
)
from App.Services import label_service

# Minimum of each class required *overall* for a dataset to be worth sealing.
MIN_CLASS_COUNT = 1


@dataclasses.dataclass
class _Row:
    recommendation_id: uuid.UUID
    label: OutcomeLabel
    snapshot: RecommendationFeatures
    split: str


def _content_hash(rows: List[_Row]) -> str:
    payload = sorted(
        "%s:%s:%s" % (r.recommendation_id, r.label.outcome.value, r.split) for r in rows)
    return hashlib.sha256("\n".join(payload).encode("utf-8")).hexdigest()


def build(
    db: Session, principal: Principal, *,
    split_at: datetime.date,
    label_definition_version: Optional[int] = None,
    from_date: Optional[datetime.date] = None,
    to_date: Optional[datetime.date] = None,
    dataset_label: Optional[str] = None,
    min_class_count: int = MIN_CLASS_COUNT,
) -> TrainingDataset:
    definition = label_service.get_definition(db, label_definition_version)
    labels = label_service.latest_mature_labels(db, definition_version=definition.version)
    if not labels:
        raise ValidationError("no mature good/bad labels to build a dataset from")

    rec_ids = list(labels.keys())
    recs = {r.id: r for r in db.execute(
        select(Recommendation).where(Recommendation.id.in_(rec_ids))).scalars().all()}
    snaps = {s.recommendation_id: s for s in db.execute(
        select(RecommendationFeatures).where(
            RecommendationFeatures.recommendation_id.in_(rec_ids))).scalars().all()}

    rows: List[_Row] = []
    feature_lib_versions = set()
    for rec_id, lbl in labels.items():
        rec = recs.get(rec_id)
        snap = snaps.get(rec_id)
        if rec is None or snap is None or rec.human_decision_at is None:
            continue
        decided = rec.human_decision_at.date()
        if from_date and decided < from_date:
            continue
        if to_date and decided > to_date:
            continue
        split = "train" if decided < split_at else "validation"
        rows.append(_Row(rec_id, lbl, snap, split))
        feature_lib_versions.add(snap.feature_lib_version)

    if not rows:
        raise ValidationError("no labeled samples in the requested date range")
    if len(feature_lib_versions) > 1:
        raise ValidationError(
            "samples span multiple feature-lib versions: %s" % sorted(feature_lib_versions))

    n_good = sum(1 for r in rows if r.label.outcome == LabelOutcome.GOOD)
    n_bad = len(rows) - n_good
    if n_good < min_class_count or n_bad < min_class_count:
        raise ValidationError(
            "insufficient class coverage (good=%d, bad=%d; need >= %d of each)"
            % (n_good, n_bad, min_class_count))

    n_train = sum(1 for r in rows if r.split == "train")
    n_val = len(rows) - n_train
    balance = decimal.Decimal(n_bad) / decimal.Decimal(len(rows))
    label = dataset_label or ("dataset-%s" % uuid.uuid4().hex[:8])

    dataset = TrainingDataset(
        dataset_label=label, feature_lib_version=next(iter(feature_lib_versions)),
        label_definition_id=definition.id, label_definition_version=definition.version,
        filter_spec_json={
            "split_at": split_at.isoformat(),
            "from_date": from_date.isoformat() if from_date else None,
            "to_date": to_date.isoformat() if to_date else None,
            "min_class_count": min_class_count,
        },
        split_strategy="out_of_time", split_at=split_at,
        n_total=len(rows), n_train=n_train, n_validation=n_val,
        n_good=n_good, n_bad=n_bad,
        class_balance=balance.quantize(decimal.Decimal("0.0001")),
        content_hash=_content_hash(rows), status="sealed", created_by=principal.user_id,
    )
    db.add(dataset)
    db.flush()
    for r in rows:
        db.add(TrainingDatasetMember(
            dataset_id=dataset.id, recommendation_id=r.recommendation_id,
            split=r.split, label_outcome=r.label.outcome, label_id=r.label.id,
            feature_snapshot_id=r.snapshot.id,
        ))
    db.flush()
    return dataset


def get(db: Session, dataset_id: uuid.UUID) -> TrainingDataset:
    d = db.execute(
        select(TrainingDataset).where(TrainingDataset.id == dataset_id)
    ).scalar_one_or_none()
    if d is None:
        raise NotFoundError("training dataset not found")
    return d


def list_datasets(db: Session) -> List[TrainingDataset]:
    return list(db.execute(
        select(TrainingDataset).order_by(TrainingDataset.created_at.desc())
    ).scalars().all())


def members(
    db: Session, dataset_id: uuid.UUID, *, split: Optional[str] = None,
) -> List[TrainingDatasetMember]:
    stmt = select(TrainingDatasetMember).where(
        TrainingDatasetMember.dataset_id == dataset_id)
    if split is not None:
        stmt = stmt.where(TrainingDatasetMember.split == split)
    return list(db.execute(
        stmt.order_by(TrainingDatasetMember.recommendation_id)).scalars().all())


def training_rows(
    db: Session, dataset_id: uuid.UUID, *, split: str = "train",
) -> List[Tuple[dict, bool]]:
    """(feature_vector, is_good) pairs for a split — the trainer's input. Feature
    vectors come from the frozen snapshot pinned by each member."""
    rows = members(db, dataset_id, split=split)
    snap_ids = [m.feature_snapshot_id for m in rows]
    vectors = {s.id: s.feature_vector for s in db.execute(
        select(RecommendationFeatures).where(
            RecommendationFeatures.id.in_(snap_ids))).scalars().all()} if snap_ids else {}
    out: List[Tuple[dict, bool]] = []
    for m in rows:
        vec = vectors.get(m.feature_snapshot_id)
        if vec is not None:
            out.append((vec, m.label_outcome == LabelOutcome.GOOD))
    return out
