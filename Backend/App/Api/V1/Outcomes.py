"""Outcome-intelligence endpoints (/api/v1): labels, label definitions, and — in
later phases — datasets and model performance.

Label *reads* (history, coverage) are compliance/platform oversight
(``outcome:read``). Publishing a label definition is a platform modelling decision
(``label:manage``, super_admin). Label *generation* is an as-of operation and
lives under /ops.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission
from App.Schemas.dataset import (
    DatasetBuildRequest,
    TrainingDatasetList,
    TrainingDatasetRead,
)
from App.Schemas.outcome import (
    LabelCoverageRead,
    LabelDefinitionList,
    LabelDefinitionPublish,
    LabelDefinitionRead,
    OutcomeLabelList,
    OutcomeLabelRead,
)
from App.Services import dataset_service, label_service

router = APIRouter(tags=["outcomes"])


@router.get("/labels/coverage", response_model=LabelCoverageRead)
def label_coverage(caller: Caller = Depends(require(Permission.OUTCOME_READ)),
                   as_of: Optional[str] = Query(None),
                   definition_version: Optional[int] = Query(None)):
    import datetime
    day = datetime.date.fromisoformat(as_of) if as_of else datetime.date.today()
    rep = label_service.coverage(caller.db, day, definition_version=definition_version)
    return LabelCoverageRead(
        as_of=rep.as_of, definition_version=rep.definition_version,
        good=rep.good, bad=rep.bad, indeterminate=rep.indeterminate,
        censored=rep.censored, mature=rep.mature, trainable=rep.trainable)


@router.get("/labels/{recommendation_id}", response_model=OutcomeLabelList)
def label_history(recommendation_id: uuid.UUID,
                  caller: Caller = Depends(require(Permission.OUTCOME_READ))):
    rows = label_service.history(caller.db, recommendation_id)
    return OutcomeLabelList(items=[OutcomeLabelRead.model_validate(r) for r in rows])


@router.get("/label-definitions", response_model=LabelDefinitionList)
def list_label_definitions(caller: Caller = Depends(require(Permission.OUTCOME_READ))):
    rows = label_service.list_definitions(caller.db)
    return LabelDefinitionList(items=[LabelDefinitionRead.model_validate(r) for r in rows])


@router.post("/label-definitions", response_model=LabelDefinitionRead, status_code=201)
def publish_label_definition(body: LabelDefinitionPublish,
                             caller: Caller = Depends(require(Permission.LABEL_MANAGE))):
    d = label_service.publish_definition(
        caller.db, caller.principal, body.config, notes=body.notes)
    return LabelDefinitionRead.model_validate(d)


# ---- training datasets ------------------------------------------------------
@router.post("/datasets", response_model=TrainingDatasetRead, status_code=201)
def build_dataset(body: DatasetBuildRequest,
                  caller: Caller = Depends(require(Permission.DATASET_MANAGE))):
    d = dataset_service.build(
        caller.db, caller.principal, split_at=body.split_at,
        label_definition_version=body.label_definition_version,
        from_date=body.from_date, to_date=body.to_date,
        dataset_label=body.dataset_label, min_class_count=body.min_class_count)
    return TrainingDatasetRead.model_validate(d)


@router.get("/datasets", response_model=TrainingDatasetList)
def list_datasets(caller: Caller = Depends(require(Permission.OUTCOME_READ))):
    rows = dataset_service.list_datasets(caller.db)
    return TrainingDatasetList(items=[TrainingDatasetRead.model_validate(r) for r in rows])


@router.get("/datasets/{dataset_id}", response_model=TrainingDatasetRead)
def get_dataset(dataset_id: uuid.UUID,
                caller: Caller = Depends(require(Permission.OUTCOME_READ))):
    return TrainingDatasetRead.model_validate(dataset_service.get(caller.db, dataset_id))
