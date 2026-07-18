"""Salary-advance request & recommendation DTOs.

Intake is deliberately thin: an employee (or an HR manager on their behalf) states
an amount and a period; everything downstream — eligibility, risk, the affordable
amount, the schedule — is decided by the engine, never supplied by the client.
"""
import datetime
import decimal
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from App.Core.enums import (
    ApprovalRecommendation,
    EligibilityResult,
    HumanDecision,
    RequestStatus,
    RiskClassification,
)


class AdvanceRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Required only when the caller is not the employee themselves (e.g. an HR
    # manager filing on behalf of an employee). Ignored for a bare employee, who
    # can only ever request for their own record.
    employee_id: Optional[uuid.UUID] = None
    requested_amount: decimal.Decimal = Field(gt=0)
    requested_period_months: int = Field(ge=1)
    purpose: Optional[str] = Field(default=None, max_length=255)
    urgency: Optional[str] = Field(default=None, max_length=40)
    preferred_schedule: Optional[Dict[str, Any]] = None


class AdvanceRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    employee_id: uuid.UUID
    requested_amount: decimal.Decimal
    requested_period_months: int
    purpose: Optional[str] = None
    urgency: Optional[str] = None
    status: RequestStatus
    created_at: datetime.datetime
    updated_at: datetime.datetime


class PaginatedRequests(BaseModel):
    items: List[AdvanceRequestRead]
    next_cursor: Optional[str] = None


class RecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    request_id: uuid.UUID
    status: RequestStatus
    eligibility_result: Optional[EligibilityResult] = None
    approval_recommendation: Optional[ApprovalRecommendation] = None
    probability_of_repayment: Optional[decimal.Decimal] = None
    risk_score: Optional[decimal.Decimal] = None
    risk_classification: Optional[RiskClassification] = None
    confidence_level: Optional[decimal.Decimal] = None
    requested_period_months: Optional[int] = None
    horizon_capped_period_months: Optional[int] = None
    affordability_cap_amount: Optional[decimal.Decimal] = None
    recommended_amount: Optional[decimal.Decimal] = None
    recommended_period_months: Optional[int] = None
    recommended_schedule_json: Optional[Dict[str, Any]] = None
    explanation_json: Optional[Dict[str, Any]] = None
    not_eligible_reasons_json: Optional[Dict[str, Any]] = None
    # human decision
    human_decision: Optional[HumanDecision] = None
    human_decision_at: Optional[datetime.datetime] = None
    override_flag: Optional[bool] = None
    decision_reason: Optional[str] = None
    final_amount: Optional[decimal.Decimal] = None
    final_period_months: Optional[int] = None
    created_at: datetime.datetime


class RequestWithRecommendation(BaseModel):
    request: AdvanceRequestRead
    recommendation: Optional[RecommendationRead] = None


class DecisionRequest(BaseModel):
    """A reviewer's binding decision. ``approve`` takes the engine's recommended
    amount/period as-is; ``modify`` supplies its own (an override if it exceeds
    what the engine recommended); ``reject`` declines the request."""

    model_config = ConfigDict(extra="forbid")

    action: str  # approve | modify | reject
    final_amount: Optional[decimal.Decimal] = Field(default=None, gt=0)
    final_period_months: Optional[int] = Field(default=None, ge=1)
    reason: Optional[str] = Field(default=None, max_length=1000)
