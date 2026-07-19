"""Operational as-of processing endpoints (/api/v1/ops).

Time-driven outcome processing is deterministic and explicit: an operator (or, in
future, a scheduled job) triggers a recompute for a given ``as_of`` rather than a
background daemon deciding when. These are platform operations, gated by
``ops:run`` (super_admin only). Later phases add label generation and monitoring
under the same prefix.
"""
from fastapi import APIRouter, Depends

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission
from App.Schemas.outcome import (
    LabelGenerateRequest,
    LabelGenerateSummary,
    RecomputeRequest,
    RecomputeSummaryRead,
)
from App.Schemas.performance import MonitoringRequest, OutcomeAlertList, OutcomeAlertRead
from App.Services import delinquency_service, label_service, monitoring_service

router = APIRouter(prefix="/ops", tags=["ops"])


@router.post("/delinquency/recompute", response_model=RecomputeSummaryRead)
def recompute_delinquency(body: RecomputeRequest,
                          caller: Caller = Depends(require(Permission.OPS_RUN))):
    summary = delinquency_service.recompute(
        caller.db, body.as_of, company_id=body.company_id)
    return RecomputeSummaryRead(
        as_of=summary.as_of, evaluated=summary.evaluated,
        transitioned=summary.transitioned)


@router.post("/labels/generate", response_model=LabelGenerateSummary)
def generate_labels(body: LabelGenerateRequest,
                    caller: Caller = Depends(require(Permission.OPS_RUN))):
    summary = label_service.generate(
        caller.db, body.as_of, definition_version=body.definition_version,
        company_id=body.company_id)
    return LabelGenerateSummary(
        as_of=summary.as_of, definition_version=summary.definition_version,
        evaluated=summary.evaluated, labeled=summary.labeled,
        by_outcome=summary.by_outcome)


@router.post("/monitoring/evaluate", response_model=OutcomeAlertList)
def evaluate_monitoring(body: MonitoringRequest,
                        caller: Caller = Depends(require(Permission.OPS_RUN))):
    alerts = monitoring_service.evaluate_thresholds(
        caller.db, body.as_of, company_id=body.company_id)
    return OutcomeAlertList(items=[OutcomeAlertRead.model_validate(a) for a in alerts])
