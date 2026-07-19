"""Repayment settlement endpoints (/api/v1/advances).

Recording a payment is a finance operation (``repayment:record``); waiving or
writing off is a loss decision held separately (``repayment:adjust``) for
separation of duties. Every write appends to the append-only ledger and
re-projects the schedule + obligation in the same transaction. Reads are open to
anyone who may read the request (``request:read``) — RLS still confines them to
the tenant.
"""
import uuid

from fastapi import APIRouter, Depends

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission
from App.Schemas.outcome import DelinquencyRead
from App.Schemas.repayment import (
    PaymentCreate,
    ReasonRequest,
    RepaymentEventList,
    RepaymentEventRead,
    RepaymentScheduleRead,
    WaiveRequest,
)
from App.Services import delinquency_service, settlement_service

router = APIRouter(prefix="/advances", tags=["repayments"])


@router.post("/{recommendation_id}/payments", response_model=RepaymentEventRead,
             status_code=201)
def post_payment(recommendation_id: uuid.UUID, body: PaymentCreate,
                 caller: Caller = Depends(require(Permission.REPAYMENT_RECORD))):
    event = settlement_service.post_payment(
        caller.db, caller.principal, recommendation_id,
        amount=body.amount, effective_date=body.effective_date,
        installment_number=body.installment_number, source=body.source, note=body.note,
    )
    return RepaymentEventRead.model_validate(event)


@router.post("/{recommendation_id}/payments/{event_id}/reverse",
             response_model=RepaymentEventRead)
def reverse_payment(recommendation_id: uuid.UUID, event_id: uuid.UUID, body: ReasonRequest,
                    caller: Caller = Depends(require(Permission.REPAYMENT_RECORD))):
    event = settlement_service.reverse_payment(
        caller.db, caller.principal, event_id, body.reason)
    return RepaymentEventRead.model_validate(event)


@router.post("/{recommendation_id}/waive", response_model=RepaymentEventRead)
def waive(recommendation_id: uuid.UUID, body: WaiveRequest,
          caller: Caller = Depends(require(Permission.REPAYMENT_ADJUST))):
    event = settlement_service.waive(
        caller.db, caller.principal, recommendation_id,
        amount=body.amount, installment_number=body.installment_number, reason=body.reason,
    )
    return RepaymentEventRead.model_validate(event)


@router.post("/{recommendation_id}/write-off", response_model=RepaymentEventRead)
def write_off(recommendation_id: uuid.UUID, body: ReasonRequest,
              caller: Caller = Depends(require(Permission.REPAYMENT_ADJUST))):
    event = settlement_service.write_off(
        caller.db, caller.principal, recommendation_id, reason=body.reason)
    return RepaymentEventRead.model_validate(event)


@router.get("/{recommendation_id}/repayments", response_model=RepaymentScheduleRead)
def get_schedule(recommendation_id: uuid.UUID,
                 caller: Caller = Depends(require(Permission.REQUEST_READ))):
    rows = settlement_service.get_schedule(caller.db, recommendation_id)
    return RepaymentScheduleRead(items=rows)


@router.get("/{recommendation_id}/ledger", response_model=RepaymentEventList)
def get_ledger(recommendation_id: uuid.UUID,
               caller: Caller = Depends(require(Permission.REQUEST_READ))):
    rows = settlement_service.ledger(caller.db, recommendation_id)
    return RepaymentEventList(items=[RepaymentEventRead.model_validate(r) for r in rows])


@router.get("/{recommendation_id}/delinquency", response_model=DelinquencyRead)
def get_delinquency(recommendation_id: uuid.UUID,
                    caller: Caller = Depends(require(Permission.REQUEST_READ))):
    return DelinquencyRead.model_validate(
        delinquency_service.state_for(caller.db, recommendation_id))
