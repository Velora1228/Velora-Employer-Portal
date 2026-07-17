"""Employee management endpoints (/api/v1/employees)."""
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile

from App.Api.Deps import Caller, require
from App.Core.enums import EmployeeStatus, EmploymentType
from App.Core.rbac import Permission
from App.Schemas.common import MessageResponse
from App.Schemas.employee import (
    EmployeeProfileResponse,
    EmployeeRead,
    EmployeeWriteRequest,
    HistoryEventCreateRequest,
    HistoryEventRead,
    ImportReportResponse,
    PaginatedEmployees,
)
from App.Services import csv_import_service, employee_service
from App.Services.employee_service import EmployeeQuery

router = APIRouter(prefix="/employees", tags=["employees"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MiB


@router.post("", response_model=EmployeeRead, status_code=201)
def create_employee(body: EmployeeWriteRequest,
                    caller: Caller = Depends(require(Permission.EMPLOYEE_WRITE))):
    employee = employee_service.create_employee(
        caller.db, caller.principal, body.model_dump(exclude_unset=True)
    )
    return EmployeeRead.model_validate(employee)


@router.get("", response_model=PaginatedEmployees)
def list_employees(
    caller: Caller = Depends(require(Permission.EMPLOYEE_READ)),
    status: Optional[EmployeeStatus] = Query(None),
    department: Optional[str] = Query(None),
    employment_type: Optional[EmploymentType] = Query(None),
    q: Optional[str] = Query(None, description="search over external id / job role / department"),
    limit: int = Query(employee_service.DEFAULT_PAGE_SIZE, ge=1, le=employee_service.MAX_PAGE_SIZE),
    cursor: Optional[str] = Query(None),
):
    page = employee_service.list_employees(
        caller.db, caller.principal,
        EmployeeQuery(status=status, department=department, employment_type=employment_type,
                      q=q, limit=limit, cursor=cursor),
    )
    return PaginatedEmployees(
        items=[EmployeeRead.model_validate(e) for e in page.items],
        next_cursor=page.next_cursor,
    )


@router.get("/{employee_id}", response_model=EmployeeRead)
def get_employee(employee_id: uuid.UUID,
                 caller: Caller = Depends(require(Permission.EMPLOYEE_READ))):
    return EmployeeRead.model_validate(
        employee_service.get_employee(caller.db, caller.principal, employee_id)
    )


@router.patch("/{employee_id}", response_model=EmployeeRead)
def update_employee(employee_id: uuid.UUID, body: EmployeeWriteRequest,
                    caller: Caller = Depends(require(Permission.EMPLOYEE_WRITE))):
    employee = employee_service.update_employee(
        caller.db, caller.principal, employee_id, body.model_dump(exclude_unset=True)
    )
    return EmployeeRead.model_validate(employee)


@router.post("/{employee_id}/deactivate", response_model=EmployeeRead)
def deactivate_employee(employee_id: uuid.UUID,
                        caller: Caller = Depends(require(Permission.EMPLOYEE_MANAGE))):
    employee = employee_service.set_status(
        caller.db, caller.principal, employee_id, EmployeeStatus.INACTIVE)
    return EmployeeRead.model_validate(employee)


@router.post("/{employee_id}/archive", response_model=EmployeeRead)
def archive_employee(employee_id: uuid.UUID,
                     caller: Caller = Depends(require(Permission.EMPLOYEE_MANAGE))):
    employee = employee_service.set_status(
        caller.db, caller.principal, employee_id, EmployeeStatus.ARCHIVED)
    return EmployeeRead.model_validate(employee)


@router.get("/{employee_id}/profile", response_model=EmployeeProfileResponse)
def employee_profile(employee_id: uuid.UUID,
                     caller: Caller = Depends(require(Permission.EMPLOYEE_READ))):
    data = employee_service.get_profile(caller.db, caller.principal, employee_id)
    return EmployeeProfileResponse(
        employee=EmployeeRead.model_validate(data.employee),
        obligations=data.obligations,
        consents=data.consents,
        history=data.history,
    )


@router.get("/{employee_id}/history", response_model=List[HistoryEventRead])
def list_history(employee_id: uuid.UUID,
                 caller: Caller = Depends(require(Permission.EMPLOYEE_READ))):
    events = employee_service.list_history(caller.db, caller.principal, employee_id)
    return [HistoryEventRead.model_validate(e) for e in events]


@router.post("/{employee_id}/history", response_model=HistoryEventRead, status_code=201)
def add_history(employee_id: uuid.UUID, body: HistoryEventCreateRequest,
                caller: Caller = Depends(require(Permission.EMPLOYEE_WRITE))):
    event = employee_service.add_history_event(
        caller.db, caller.principal, employee_id, body.model_dump(exclude_unset=True))
    return HistoryEventRead.model_validate(event)


@router.post("/import", response_model=ImportReportResponse)
def import_csv(response: Response,
               file: UploadFile = File(...),
               caller: Caller = Depends(require(Permission.EMPLOYEE_IMPORT))):
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        response.status_code = 413
        return ImportReportResponse(
            total_rows=0, created=0, updated=0, failed=0, applied=False,
            file_errors=["file exceeds %d bytes" % MAX_UPLOAD_BYTES],
        )
    report = csv_import_service.import_employees(caller.db, caller.principal, content)
    # A rejected upload (validation failures) is a client error; a clean run is 200.
    if not report.applied:
        response.status_code = 422
    return ImportReportResponse(**report.as_dict())
