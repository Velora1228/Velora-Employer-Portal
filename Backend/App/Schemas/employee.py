"""Employee domain DTOs.

Write requests are intentionally permissive (loose types) because the single
source of truth for field validation is ``Services/employee_validation`` — the
same core the CSV importer uses. Pydantic here only forbids unknown fields and
shapes the OpenAPI contract; business rules (dates, enums, coherence) are applied
in the service so the API and CSV paths cannot diverge.
"""
import datetime
import decimal
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from App.Core.enums import (
    ConsentType,
    EmployeeStatus,
    EmploymentType,
    ObligationStatus,
    ObligationType,
)


class EmployeeWriteRequest(BaseModel):
    """Create (all required fields enforced by the service) and PATCH (send only
    what changes) share this shape. Unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")

    employee_external_id: Optional[str] = None
    date_of_joining: Optional[str] = None
    employment_type: Optional[str] = None
    job_role: Optional[str] = None
    department: Optional[str] = None
    work_location: Optional[str] = None
    contract_end_date: Optional[str] = None
    probation_status: Optional[bool] = None
    notice_flag: Optional[bool] = None
    resignation_date: Optional[str] = None
    gross_salary: Optional[decimal.Decimal] = None
    net_salary: Optional[decimal.Decimal] = None
    status: Optional[str] = None


class EmployeeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    employee_external_id: str
    date_of_joining: datetime.date
    employment_type: EmploymentType
    status: EmployeeStatus
    job_role: Optional[str] = None
    department: Optional[str] = None
    work_location: Optional[str] = None
    contract_end_date: Optional[datetime.date] = None
    probation_status: bool
    notice_flag: bool
    resignation_date: Optional[datetime.date] = None
    gross_salary: Optional[decimal.Decimal] = None
    net_salary: Optional[decimal.Decimal] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime


class PaginatedEmployees(BaseModel):
    items: List[EmployeeRead]
    next_cursor: Optional[str] = None


class ObligationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    obligation_type: ObligationType
    status: ObligationStatus
    outstanding_balance: Optional[decimal.Decimal] = None
    monthly_deduction: Optional[decimal.Decimal] = None


class ConsentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    consent_type: ConsentType
    granted_at: datetime.datetime
    expires_at: Optional[datetime.datetime] = None
    revoked_at: Optional[datetime.datetime] = None


class HistoryEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    event_type: str
    event_date: datetime.date
    details_json: Optional[Dict[str, Any]] = None
    created_at: datetime.datetime


class HistoryEventCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_type: str
    event_date: str
    details_json: Optional[Dict[str, Any]] = None


class EmployeeProfileResponse(BaseModel):
    employee: EmployeeRead
    obligations: List[ObligationRead]
    consents: List[ConsentRead]
    history: List[HistoryEventRead]


# ---- CSV import report -------------------------------------------------------
class ImportRowResult(BaseModel):
    row_number: int
    status: str
    employee_external_id: Optional[str] = None
    errors: List[Dict[str, str]] = []


class ImportReportResponse(BaseModel):
    total_rows: int
    created: int
    updated: int
    failed: int
    applied: bool
    file_errors: List[str] = []
    rows: List[ImportRowResult] = []
