"""Training-dataset and training DTOs (M6 Phase 4)."""
import datetime
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class DatasetBuildRequest(BaseModel):
    split_at: datetime.date
    label_definition_version: Optional[int] = None
    from_date: Optional[datetime.date] = None
    to_date: Optional[datetime.date] = None
    dataset_label: Optional[str] = None
    min_class_count: int = 1


class TrainingDatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_label: str
    feature_lib_version: Optional[str] = None
    label_definition_version: int
    split_strategy: str
    split_at: Optional[datetime.date] = None
    n_total: int
    n_train: int
    n_validation: int
    n_good: int
    n_bad: int
    class_balance: Optional[float] = None
    content_hash: Optional[str] = None
    status: str
    filter_spec_json: Optional[Dict[str, Any]] = None
    created_at: datetime.datetime


class TrainingDatasetList(BaseModel):
    items: List[TrainingDatasetRead]


class TrainRequest(BaseModel):
    dataset_id: uuid.UUID
    version_label: Optional[str] = None
