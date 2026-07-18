"""Company (tenant) DTOs. Companies are the tenant boundary; only super_admin
creates them, and creation atomically provisions the default policy (v1)."""
import datetime
import decimal
import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict


class CompanyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    industry: Optional[str] = None
    size_band: Optional[str] = None
    payroll_cycle: Optional[str] = None
    employer_financial_health_flag: Optional[str] = None
    historical_default_rate: Optional[float] = None


class CompanyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    industry: Optional[str] = None
    size_band: Optional[str] = None
    payroll_cycle: Optional[str] = None
    employer_financial_health_flag: Optional[str] = None
    historical_default_rate: Optional[decimal.Decimal] = None
    created_at: datetime.datetime
