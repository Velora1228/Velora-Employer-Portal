"""The model registry: the lifecycle authority over ``model_versions``.

Models are shared platform infrastructure (a global table, not tenant-scoped).
A model is registered ``shadow``, promoted to ``active`` (exactly one active per
scope — global, or a single company for future per-company calibration), and
eventually ``retired``. Promotion is transactional: it retires the incumbent in
the same scope before activating the challenger, and a partial unique index
(migration 0007) makes "one active per scope" a database guarantee, not a
convention. Rollback is just promoting a previously-retired version.

Serving resolves the active model by scope: a company's own active model wins,
otherwise the global active model (the seeded heuristic today).

Auditing note: model changes are written via ``audit_service`` keyed by the
model's ``company_id``. Global models (``company_id IS NULL``) inherit the
documented M2 limitation — tenant-less audit rows are skipped — so their trail is
the ``model_versions`` row + status transitions themselves. A dedicated platform
audit log is deferred (out of M5 scope).
"""
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import AuditAction, ModelKind, ModelStatus
from App.Core.errors import ConflictError, NotFoundError, ScoringUnavailable, ValidationError
from App.Db.models import ModelEvaluation, ModelVersion
from App.Services import audit_service

# Kinds that must carry a servable artifact (a JSON scorecard); the heuristic is
# code, so it must NOT reference an artifact.
_ARTIFACT_REQUIRED = frozenset({ModelKind.TRAINED_GLOBAL, ModelKind.TRAINED_CALIBRATED})


def _is_loop_trained(mv: ModelVersion) -> bool:
    """A model produced by Velora's own learning loop — trained/calibrated from a
    sealed training dataset. These are the models the promotion gate governs; an
    externally-registered scorecard (operator-attested, no Velora dataset) and the
    heuristic are exempt, so the bootstrap/no-labels path is unchanged."""
    return (mv.model_kind in _ARTIFACT_REQUIRED
            and (mv.training_data_snapshot_ref or "").startswith("dataset:"))


def get_active_model(db: Session, *, company_id: Optional[uuid.UUID] = None) -> ModelVersion:
    """The model that serves ``company_id``: its own active model if one exists,
    else the global active model. Raises if neither exists."""
    if company_id is not None:
        own = db.execute(
            select(ModelVersion).where(
                ModelVersion.company_id == company_id,
                ModelVersion.status == ModelStatus.ACTIVE,
            )
        ).scalars().first()
        if own is not None:
            return own
    glob = db.execute(
        select(ModelVersion).where(
            ModelVersion.company_id.is_(None),
            ModelVersion.status == ModelStatus.ACTIVE,
        )
    ).scalars().first()
    if glob is None:
        raise ScoringUnavailable("no active model version is registered")
    return glob


def get_model(db: Session, model_version_id: uuid.UUID) -> ModelVersion:
    mv = db.execute(
        select(ModelVersion).where(ModelVersion.id == model_version_id)
    ).scalar_one_or_none()
    if mv is None:
        raise NotFoundError("model version not found")
    return mv


def list_models(
    db: Session, *, company_id: Optional[uuid.UUID] = None,
    status: Optional[ModelStatus] = None,
) -> List[ModelVersion]:
    stmt = select(ModelVersion)
    if company_id is not None:
        stmt = stmt.where(ModelVersion.company_id == company_id)
    if status is not None:
        stmt = stmt.where(ModelVersion.status == status)
    return list(db.execute(stmt.order_by(ModelVersion.created_at.desc())).scalars().all())


def register_model(
    db: Session, principal: Principal, *,
    version_label: str, model_kind: ModelKind,
    company_id: Optional[uuid.UUID] = None,
    artifact_uri: Optional[str] = None,
    feature_lib_version: Optional[str] = None,
    training_data_snapshot_ref: Optional[str] = None,
    metrics: Optional[Dict[str, Any]] = None,
) -> ModelVersion:
    """Register a new model version. Always enters as ``shadow`` — promotion is a
    separate, deliberate step. Trained kinds must carry a servable artifact."""
    label = (version_label or "").strip()
    if not label:
        raise ValidationError("version_label is required",
                              details={"fields": {"version_label": "required"}})
    if model_kind in _ARTIFACT_REQUIRED and not artifact_uri:
        raise ValidationError("a %s model requires an artifact_uri" % model_kind.value,
                              details={"fields": {"artifact_uri": "required"}})
    if model_kind == ModelKind.HEURISTIC and artifact_uri:
        raise ValidationError("a heuristic model must not reference an artifact")
    if db.execute(select(ModelVersion).where(
            ModelVersion.version_label == label)).scalars().first() is not None:
        raise ConflictError("a model version with that label already exists")

    mv = ModelVersion(
        version_label=label, model_kind=model_kind, status=ModelStatus.SHADOW,
        company_id=company_id, artifact_uri=artifact_uri,
        feature_lib_version=feature_lib_version,
        training_data_snapshot_ref=training_data_snapshot_ref, metrics_json=metrics,
    )
    db.add(mv)
    db.flush()
    _audit(db, principal, mv, "model_registered")
    return mv


def promote_model(db: Session, principal: Principal, model_version_id: uuid.UUID) -> ModelVersion:
    """Make a version the active one for its scope, retiring the incumbent. Also
    the rollback path (promote a previously-retired version)."""
    target = get_model(db, model_version_id)
    if target.status == ModelStatus.ACTIVE:
        return target  # already serving

    # Gate: a loop-trained model cannot reach production without a passing
    # out-of-time evaluation (Phase 5). Hard invariant in the lifecycle authority.
    if _is_loop_trained(target):
        passed = db.execute(
            select(ModelEvaluation).where(
                ModelEvaluation.model_version_id == target.id,
                ModelEvaluation.passed_gate.is_(True),
            )
        ).scalars().first()
        if passed is None:
            raise ConflictError(
                "a dataset-trained model requires a passing evaluation before "
                "promotion; run POST /models/{id}/evaluate first")

    incumbent = db.execute(
        select(ModelVersion).where(
            (ModelVersion.company_id == target.company_id)
            if target.company_id is not None
            else ModelVersion.company_id.is_(None),
            ModelVersion.status == ModelStatus.ACTIVE,
            ModelVersion.id != target.id,
        )
    ).scalars().first()
    if incumbent is not None:
        incumbent.status = ModelStatus.RETIRED
        db.flush()  # free the single-active slot before claiming it

    target.status = ModelStatus.ACTIVE
    db.flush()
    _audit(db, principal, target, "model_promoted",
           extra={"retired": str(incumbent.id) if incumbent else None})
    return target


def retire_model(db: Session, principal: Principal, model_version_id: uuid.UUID) -> ModelVersion:
    """Retire a version. Refuses to retire the last active model in a scope — the
    engine must always have something to serve; promote a replacement instead."""
    target = get_model(db, model_version_id)
    if target.status == ModelStatus.ACTIVE:
        others = db.execute(
            select(ModelVersion).where(
                (ModelVersion.company_id == target.company_id)
                if target.company_id is not None
                else ModelVersion.company_id.is_(None),
                ModelVersion.status == ModelStatus.ACTIVE,
                ModelVersion.id != target.id,
            )
        ).scalars().first()
        if others is None:
            raise ConflictError(
                "cannot retire the only active model in its scope; promote a "
                "replacement first")
    target.status = ModelStatus.RETIRED
    db.flush()
    _audit(db, principal, target, "model_retired")
    return target


def _audit(db, principal, mv: ModelVersion, event: str,
           extra: Optional[Dict[str, Any]] = None) -> None:
    detail = {"event": event, "model_version": mv.version_label,
              "model_kind": mv.model_kind.value, "status": mv.status.value,
              "scope": "global" if mv.company_id is None else str(mv.company_id)}
    if extra:
        detail.update(extra)
    audit_service.record_event(
        db, company_id=mv.company_id, actor_user_id=principal.user_id,
        action=AuditAction.MODEL_CHANGE, entity_type="model_version",
        entity_id=mv.id, detail=detail,
    )
