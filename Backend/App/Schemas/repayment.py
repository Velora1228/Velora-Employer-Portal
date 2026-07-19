"""Repayment settlement DTOs (M6 Phase 1)."""
import datetime
import uuid
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from App.Core.enums import DataSource, RepaymentEventType, RepaymentStatus


class PaymentCreate(BaseModel):
    amount: float = Field(gt=0)
    effective_date: Optional[datetime.date] = None
    installment_number: Optional[int] = Field(default=None, ge=1)
    source: Optional[DataSource] = None
    note: Optional[str] = None


class WaiveRequest(BaseModel):
    reason: str = Field(min_length=1)
    amount: Optional[float] = Field(default=None, gt=0)
    installment_number: Optional[int] = Field(default=None, ge=1)


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=1)


class RepaymentEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recommendation_id: uuid.UUID
    repayment_record_id: Optional[uuid.UUID] = None
    event_type: RepaymentEventType
    amount: float
    effective_date: datetime.date
    reverses_event_id: Optional[uuid.UUID] = None
    source: Optional[DataSource] = None
    note: Optional[str] = None
    created_at: datetime.datetime


class RepaymentEventList(BaseModel):
    items: List[RepaymentEventRead]


class RepaymentRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    installment_number: int
    due_date: datetime.date
    amount_due: float
    amount_paid: Optional[float] = None
    paid_at: Optional[datetime.datetime] = None
    status: RepaymentStatus


class RepaymentScheduleRead(BaseModel):
    items: List[RepaymentRecordRead]
