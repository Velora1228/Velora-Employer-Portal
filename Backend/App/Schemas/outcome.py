"""Outcome-domain DTOs: delinquency (Phase 2) and labels (Phase 3)."""
import datetime
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from App.Core.enums import DelinquencyState, LabelOutcome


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


# ---- labels -----------------------------------------------------------------
class LabelGenerateRequest(BaseModel):
    as_of: datetime.date
    definition_version: Optional[int] = None
    company_id: Optional[uuid.UUID] = None


class LabelGenerateSummary(BaseModel):
    as_of: datetime.date
    definition_version: int
    evaluated: int
    labeled: int
    by_outcome: Dict[str, int]


class OutcomeLabelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recommendation_id: uuid.UUID
    label_definition_version: int
    outcome: LabelOutcome
    is_mature: bool
    as_of: datetime.date
    matured_at: Optional[datetime.date] = None
    observed_dpd: Optional[int] = None
    recovery_ratio: Optional[float] = None
    reason: Optional[str] = None
    provenance_json: Optional[Dict[str, Any]] = None
    created_at: datetime.datetime


class OutcomeLabelList(BaseModel):
    items: List[OutcomeLabelRead]


class LabelCoverageRead(BaseModel):
    as_of: datetime.date
    definition_version: int
    good: int
    bad: int
    indeterminate: int
    censored: int
    mature: int
    trainable: int


class LabelDefinitionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version: int
    is_active: bool
    config_json: Dict[str, Any]
    notes: Optional[str] = None
    created_at: datetime.datetime


class LabelDefinitionList(BaseModel):
    items: List[LabelDefinitionRead]


class LabelDefinitionPublish(BaseModel):
    config: Dict[str, Any]
    notes: Optional[str] = None
