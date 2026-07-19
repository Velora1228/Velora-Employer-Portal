"""Outcome-domain DTOs: delinquency (Phase 2) and, later, labels (Phase 3)."""
import datetime
import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from App.Core.enums import DelinquencyState


class RecomputeRequest(BaseModel):
    as_of: datetime.date
    company_id: Optional[uuid.UUID] = None


class RecomputeSummaryRead(BaseModel):
    as_of: datetime.date
    evaluated: int
    transitioned: int


class DelinquencyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recommendation_id: uuid.UUID
    as_of: datetime.date
    days_past_due: int
    worst_dpd: int
    delinquency_state: DelinquencyState
    outstanding_amount: Optional[float] = None
    oldest_unpaid_due_date: Optional[datetime.date] = None
    missed_installments: int
    first_payment_default: bool
    ever_defaulted: bool
    entered_default_at: Optional[datetime.date] = None
    settled_at: Optional[datetime.date] = None
