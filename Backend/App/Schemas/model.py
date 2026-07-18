"""Model-registry DTOs. ``protected_namespaces=()`` is set because these carry
``model_kind`` fields, which would otherwise collide with pydantic's reserved
``model_`` namespace."""
import datetime
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from App.Core.enums import ModelKind, ModelStatus


class ModelRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    version_label: str
    model_kind: ModelKind
    company_id: Optional[uuid.UUID] = None
    feature_lib_version: Optional[str] = None
    training_data_snapshot_ref: Optional[str] = None
    metrics: Optional[Dict[str, Any]] = None
    # Trained kinds carry their scorecard inline; it is stored in the artifact
    # store and referenced by artifact_uri. Heuristic models omit it.
    artifact: Optional[Dict[str, Any]] = None


class ModelVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: uuid.UUID
    version_label: str
    model_kind: ModelKind
    status: ModelStatus
    company_id: Optional[uuid.UUID] = None
    trained_at: Optional[datetime.datetime] = None
    training_data_snapshot_ref: Optional[str] = None
    metrics_json: Optional[Dict[str, Any]] = None
    artifact_uri: Optional[str] = None
    feature_lib_version: Optional[str] = None
    created_at: datetime.datetime


class ModelVersionList(BaseModel):
    items: List[ModelVersionRead]


class ModelScoreRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: uuid.UUID
    model_version_id: uuid.UUID
    role: str  # champion | shadow
    probability_of_repayment: Optional[float] = None
    risk_score: Optional[float] = None
    confidence: Optional[float] = None
    is_calibrated: Optional[bool] = None
    explanation_json: Optional[Dict[str, Any]] = None
    created_at: datetime.datetime


class ModelScoreList(BaseModel):
    items: List[ModelScoreRead]


class FeatureSkewResponse(BaseModel):
    recommendation_id: uuid.UUID
    matched: bool
    diffs: List[Dict[str, Any]]
    feature_lib_version: Optional[str] = None


class ScoreDriftResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    model_version_id: uuid.UUID
    psi: Optional[float] = None
    n_baseline: int
    n_current: int
