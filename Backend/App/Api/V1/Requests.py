"""Salary-advance request endpoints (/api/v1/requests).

``POST`` files a request and runs the engine synchronously in the same
transaction, so the caller gets the recommendation back atomically — either the
whole thing commits (request + recommendation + frozen snapshot) or nothing does.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query

from App.Api.Deps import Caller, require
from App.Core.enums import RequestStatus
from App.Core.errors import NotFoundError
from App.Core.rbac import Permission
from App.Schemas.model import FeatureSkewResponse, ModelScoreList, ModelScoreRead
from App.Schemas.request import (
    AdvanceRequestCreate,
    AdvanceRequestRead,
    DecisionRequest,
    PaginatedRequests,
    RecommendationRead,
    RequestWithRecommendation,
)
from App.Services import engine_service, request_service, shadow_service, skew_service
from App.Services.request_service import RequestQuery

router = APIRouter(prefix="/requests", tags=["requests"])


@router.post("", response_model=RequestWithRecommendation, status_code=201)
def create_request(body: AdvanceRequestCreate,
                   caller: Caller = Depends(require(Permission.REQUEST_CREATE))):
    req = request_service.create_request(
        caller.db, caller.principal, body.model_dump(exclude_unset=True))
    rec = engine_service.assess(caller.db, caller.principal, req)
    return RequestWithRecommendation(
        request=AdvanceRequestRead.model_validate(req),
        recommendation=RecommendationRead.model_validate(rec),
    )


@router.get("", response_model=PaginatedRequests)
def list_requests(
    caller: Caller = Depends(require(Permission.REQUEST_READ)),
    status: Optional[RequestStatus] = Query(None),
    employee_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(request_service.DEFAULT_PAGE_SIZE, ge=1,
                       le=request_service.MAX_PAGE_SIZE),
    cursor: Optional[str] = Query(None),
):
    page = request_service.list_requests(
        caller.db, caller.principal,
        RequestQuery(status=status, employee_id=employee_id, limit=limit, cursor=cursor),
    )
    return PaginatedRequests(
        items=[AdvanceRequestRead.model_validate(r) for r in page.items],
        next_cursor=page.next_cursor,
    )


@router.get("/{request_id}", response_model=AdvanceRequestRead)
def get_request(request_id: uuid.UUID,
                caller: Caller = Depends(require(Permission.REQUEST_READ))):
    return AdvanceRequestRead.model_validate(
        request_service.get_request(caller.db, caller.principal, request_id))


@router.get("/{request_id}/recommendation", response_model=RecommendationRead)
def get_recommendation(request_id: uuid.UUID,
                       caller: Caller = Depends(require(Permission.RECOMMENDATION_READ))):
    rec = request_service.get_recommendation(caller.db, caller.principal, request_id)
    if rec is None:
        raise NotFoundError("no recommendation for this request")
    return RecommendationRead.model_validate(rec)


@router.get("/{request_id}/model-scores", response_model=ModelScoreList)
def model_scores(request_id: uuid.UUID,
                 caller: Caller = Depends(require(Permission.MODEL_READ))):
    """Champion + shadow scores for a request (model-ops / compliance view)."""
    rows = shadow_service.list_scores(caller.db, request_id)
    return ModelScoreList(items=[ModelScoreRead.model_validate(s) for s in rows])


@router.get("/{request_id}/feature-skew", response_model=FeatureSkewResponse)
def feature_skew(request_id: uuid.UUID,
                 caller: Caller = Depends(require(Permission.MODEL_READ))):
    """Recompute the request's features from raw and diff against the frozen
    snapshot (train/serve skew check)."""
    return FeatureSkewResponse(**skew_service.check_request_skew(caller.db, request_id))


@router.post("/{request_id}/decision", response_model=RecommendationRead)
def decide(request_id: uuid.UUID, body: DecisionRequest,
           caller: Caller = Depends(require(Permission.REQUEST_DECIDE))):
    rec = request_service.decide(
        caller.db, caller.principal, request_id, body.model_dump(exclude_unset=True))
    return RecommendationRead.model_validate(rec)
