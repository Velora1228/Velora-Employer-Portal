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
from App.Schemas.outcome import RecomputeRequest, RecomputeSummaryRead
from App.Services import delinquency_service

router = APIRouter(prefix="/ops", tags=["ops"])


@router.post("/delinquency/recompute", response_model=RecomputeSummaryRead)
def recompute_delinquency(body: RecomputeRequest,
                          caller: Caller = Depends(require(Permission.OPS_RUN))):
    summary = delinquency_service.recompute(
        caller.db, body.as_of, company_id=body.company_id)
    return RecomputeSummaryRead(
        as_of=summary.as_of, evaluated=summary.evaluated,
        transitioned=summary.transitioned)
