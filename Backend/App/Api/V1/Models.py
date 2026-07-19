"""Model-registry endpoints (/api/v1/models).

Managing models is a platform operation: writes require ``model:manage``
(super_admin), reads require ``model:read``. Registering a trained model uploads
its JSON scorecard into the artifact store and records the reference.
"""
import datetime
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query

from App.Api.Deps import Caller, require
from App.Core.enums import ModelStatus
from App.Core.rbac import Permission
from App.Schemas.dataset import TrainRequest
from App.Schemas.model import (
    ModelRegisterRequest,
    ModelVersionList,
    ModelVersionRead,
    ScoreDriftResponse,
)
from App.Services import artifact_store, model_registry, skew_service
from App.Services.Training import pipeline as training_pipeline

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=ModelVersionList)
def list_models(
    caller: Caller = Depends(require(Permission.MODEL_READ)),
    status: Optional[ModelStatus] = Query(None),
    company_id: Optional[uuid.UUID] = Query(None),
):
    rows = model_registry.list_models(caller.db, company_id=company_id, status=status)
    return ModelVersionList(items=[ModelVersionRead.model_validate(m) for m in rows])


@router.get("/active", response_model=ModelVersionRead)
def active_model(
    caller: Caller = Depends(require(Permission.MODEL_READ)),
    company_id: Optional[uuid.UUID] = Query(None),
):
    return ModelVersionRead.model_validate(
        model_registry.get_active_model(caller.db, company_id=company_id))


@router.get("/{model_id}", response_model=ModelVersionRead)
def get_model(model_id: uuid.UUID,
              caller: Caller = Depends(require(Permission.MODEL_READ))):
    return ModelVersionRead.model_validate(model_registry.get_model(caller.db, model_id))


@router.post("", response_model=ModelVersionRead, status_code=201)
def register_model(body: ModelRegisterRequest,
                   caller: Caller = Depends(require(Permission.MODEL_MANAGE))):
    artifact_uri = None
    if body.artifact is not None:
        store = artifact_store.default_store()
        key = "models/%s.json" % uuid.uuid4()
        artifact_uri = artifact_store.put_json(store, key, body.artifact)
    mv = model_registry.register_model(
        caller.db, caller.principal,
        version_label=body.version_label, model_kind=body.model_kind,
        company_id=body.company_id, artifact_uri=artifact_uri,
        feature_lib_version=body.feature_lib_version,
        training_data_snapshot_ref=body.training_data_snapshot_ref,
        metrics=body.metrics,
    )
    return ModelVersionRead.model_validate(mv)


@router.get("/{model_id}/score-drift", response_model=ScoreDriftResponse)
def score_drift(model_id: uuid.UUID,
                split_at: datetime.datetime = Query(...),
                caller: Caller = Depends(require(Permission.MODEL_READ))):
    """PSI of the model's scores before vs after ``split_at``."""
    return ScoreDriftResponse(**skew_service.score_drift(caller.db, model_id, split_at))


@router.post("/train", response_model=ModelVersionRead, status_code=201)
def train_model(body: TrainRequest,
                caller: Caller = Depends(require(Permission.TRAINING_RUN))):
    """Train a supervised scorecard from a sealed dataset and register it as a
    shadow model (never auto-promoted; promotion is evaluation-gated)."""
    mv = training_pipeline.train_on_dataset(
        caller.db, caller.principal, body.dataset_id, version_label=body.version_label)
    return ModelVersionRead.model_validate(mv)


@router.post("/{model_id}/promote", response_model=ModelVersionRead)
def promote_model(model_id: uuid.UUID,
                  caller: Caller = Depends(require(Permission.MODEL_MANAGE))):
    return ModelVersionRead.model_validate(
        model_registry.promote_model(caller.db, caller.principal, model_id))


@router.post("/{model_id}/retire", response_model=ModelVersionRead)
def retire_model(model_id: uuid.UUID,
                 caller: Caller = Depends(require(Permission.MODEL_MANAGE))):
    return ModelVersionRead.model_validate(
        model_registry.retire_model(caller.db, caller.principal, model_id))
