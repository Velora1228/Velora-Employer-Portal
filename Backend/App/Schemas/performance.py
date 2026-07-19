"""Model-performance, evaluation, calibration, and monitoring DTOs (M6 Phase 5)."""
import datetime
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class EvaluateRequest(BaseModel):
    dataset_id: uuid.UUID
    split: str = "validation"


class CalibrateRequest(BaseModel):
    dataset_id: uuid.UUID
    version_label: Optional[str] = None


class ModelMetricsRead(BaseModel):
    model_version_id: uuid.UUID
    dataset_id: uuid.UUID
    split: str
    metrics: Dict[str, Any]


class ModelEvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_version_id: uuid.UUID
    dataset_id: uuid.UUID
    baseline_model_version_id: Optional[uuid.UUID] = None
    split: str
    metrics_json: Optional[Dict[str, Any]] = None
    comparison_json: Optional[Dict[str, Any]] = None
    verdict: str
    passed_gate: bool
    created_at: datetime.datetime


class ModelEvaluationList(BaseModel):
    items: List[ModelEvaluationRead]


class MonitoringRequest(BaseModel):
    as_of: datetime.date
    company_id: Optional[uuid.UUID] = None


class OutcomeAlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    as_of: datetime.date
    alert_type: str
    severity: str
    metric: Optional[str] = None
    value: Optional[float] = None
    threshold: Optional[float] = None
    detail_json: Optional[Dict[str, Any]] = None
    created_at: datetime.datetime


class OutcomeAlertList(BaseModel):
    items: List[OutcomeAlertRead]
