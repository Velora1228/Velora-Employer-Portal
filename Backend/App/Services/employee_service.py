"""Employee lifecycle, query, and profile aggregation.

Runs in the caller's tenant-scoped session (from ``Api/Deps``), so RLS confines
every query to the caller's company automatically. Two extra rules layered on
top of tenancy:

* **Ownership** — a bare ``employee`` role may read only its *own* record
  (matched via the ``employee_id`` on its token). Enforced here, not in RLS,
  because RLS is company-level.
* **Soft lifecycle** — employees are never hard-deleted (requests/recommendations
  reference them); deactivate/archive only transition ``status``.

Financial obligations, consent, and history are READ here for the aggregated
profile but their write paths belong to their own domains (M4+). Protected
``employee_monitor_attributes`` are never touched by this service.
"""
import base64
import datetime
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import AuditAction, EmployeeStatus, EmploymentType, UserRole
from App.Core.errors import ConflictError, NotFoundError, ValidationError
from App.Db.models import (
    ConsentRecord,
    Employee,
    EmploymentHistoryEvent,
    FinancialObligation,
)
from App.Services import audit_service, employee_validation

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


# ---- query / pagination types ----------------------------------------------
@dataclass
class EmployeeQuery:
    status: Optional[EmployeeStatus] = None
    department: Optional[str] = None
    employment_type: Optional[EmploymentType] = None
    q: Optional[str] = None                 # free-text over external_id/job_role/department
    limit: int = DEFAULT_PAGE_SIZE
    cursor: Optional[str] = None            # opaque keyset cursor


@dataclass
class Page:
    items: List[Employee]
    next_cursor: Optional[str]


@dataclass
class EmployeeProfileData:
    employee: Employee
    obligations: List[FinancialObligation] = field(default_factory=list)
    consents: List[ConsentRecord] = field(default_factory=list)
    history: List[EmploymentHistoryEvent] = field(default_factory=list)


# ---- helpers ----------------------------------------------------------------
def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _tenant(principal: Principal) -> uuid.UUID:
    if principal.company_id is None:
        # super_admin has no home tenant; employee ops require one.
        raise ValidationError("employee operations require a tenant context")
    return principal.company_id


def _enforce_ownership(principal: Principal, employee_id: uuid.UUID) -> None:
    """A bare employee may only touch its own record; anything else 404s (we do
    not reveal that another employee id exists)."""
    if principal.role == UserRole.EMPLOYEE and principal.employee_id != employee_id:
        raise NotFoundError("employee not found")


def _encode_cursor(emp: Employee) -> str:
    raw = "%s|%s" % (emp.created_at.isoformat(), emp.id)
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor: str) -> Tuple[datetime.datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        ts, _, ident = raw.partition("|")
        return datetime.datetime.fromisoformat(ts), uuid.UUID(ident)
    except (ValueError, TypeError):
        raise ValidationError("invalid pagination cursor")


# ---- write / lifecycle ------------------------------------------------------
def _apply(employee: Employee, data: Dict[str, Any]) -> None:
    for field_name, value in data.items():
        setattr(employee, field_name, value)


def create_employee(db: Session, principal: Principal, raw: Dict[str, Any]) -> Employee:
    company_id = _tenant(principal)
    data = employee_validation.validate_or_raise(raw, partial=False)
    employee = Employee(company_id=company_id)
    _apply(employee, data)
    # Savepoint so a duplicate-key violation unwinds only this insert, leaving the
    # surrounding request transaction intact and usable.
    try:
        with db.begin_nested():
            db.add(employee)
            db.flush()
    except IntegrityError:
        raise ConflictError(
            "an employee with external id '%s' already exists"
            % data.get("employee_external_id")
        )
    audit_service.record_event(
        db, company_id=company_id, actor_user_id=principal.user_id,
        action=AuditAction.CREATE, entity_type="employee", entity_id=employee.id,
        detail={"event": "employee_created",
                "employee_external_id": data.get("employee_external_id")},
    )
    return employee


def get_employee(db: Session, principal: Principal, employee_id: uuid.UUID) -> Employee:
    _enforce_ownership(principal, employee_id)
    employee = db.execute(
        select(Employee).where(Employee.id == employee_id)
    ).scalar_one_or_none()
    if employee is None:
        raise NotFoundError("employee not found")
    return employee


def update_employee(
    db: Session, principal: Principal, employee_id: uuid.UUID, raw: Dict[str, Any]
) -> Employee:
    employee = get_employee(db, principal, employee_id)
    data = employee_validation.validate_or_raise(raw, partial=True)
    # Changing the business key could collide; guard it with a savepoint.
    _apply(employee, data)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        raise ConflictError("employee external id already in use")
    audit_service.record_event(
        db, company_id=employee.company_id, actor_user_id=principal.user_id,
        action=AuditAction.UPDATE, entity_type="employee", entity_id=employee.id,
        detail={"event": "employee_updated", "fields": sorted(data.keys())},
    )
    return employee


def set_status(
    db: Session, principal: Principal, employee_id: uuid.UUID, status: EmployeeStatus
) -> Employee:
    employee = get_employee(db, principal, employee_id)
    previous = employee.status
    employee.status = status
    audit_service.record_event(
        db, company_id=employee.company_id, actor_user_id=principal.user_id,
        action=AuditAction.UPDATE, entity_type="employee", entity_id=employee.id,
        detail={"event": "status_changed", "from": previous.value if previous else None,
                "to": status.value},
    )
    return employee


def upsert_employee(
    db: Session, principal: Principal, raw: Dict[str, Any]
) -> Tuple[Employee, bool]:
    """Create or update by (company_id, employee_external_id). Returns (row, created).

    Used by the CSV importer. Requires a full (non-partial) record because a CSV
    row is a complete statement of the employee.
    """
    company_id = _tenant(principal)
    data = employee_validation.validate_or_raise(raw, partial=False)
    external_id = data["employee_external_id"]
    existing = db.execute(
        select(Employee).where(Employee.employee_external_id == external_id)
    ).scalar_one_or_none()
    if existing is None:
        employee = Employee(company_id=company_id)
        _apply(employee, data)
        db.add(employee)
        db.flush()
        return employee, True
    _apply(existing, data)
    db.flush()
    return existing, False


# ---- query ------------------------------------------------------------------
def list_employees(db: Session, principal: Principal, query: EmployeeQuery) -> Page:
    # Employees see only themselves.
    if principal.role == UserRole.EMPLOYEE:
        if principal.employee_id is None:
            return Page(items=[], next_cursor=None)
        one = db.execute(
            select(Employee).where(Employee.id == principal.employee_id)
        ).scalar_one_or_none()
        return Page(items=[one] if one else [], next_cursor=None)

    limit = max(1, min(query.limit or DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE))
    stmt = select(Employee)
    if query.status is not None:
        stmt = stmt.where(Employee.status == query.status)
    if query.department:
        stmt = stmt.where(Employee.department == query.department)
    if query.employment_type is not None:
        stmt = stmt.where(Employee.employment_type == query.employment_type)
    if query.q:
        like = "%%%s%%" % query.q.strip()
        stmt = stmt.where(
            Employee.employee_external_id.ilike(like)
            | Employee.job_role.ilike(like)
            | Employee.department.ilike(like)
        )
    # Keyset pagination on the stable (created_at, id) order.
    if query.cursor:
        c_ts, c_id = _decode_cursor(query.cursor)
        # Postgres row-value comparison — a correct, index-friendly keyset seek.
        stmt = stmt.where(tuple_(Employee.created_at, Employee.id) > tuple_(c_ts, c_id))
    stmt = stmt.order_by(Employee.created_at, Employee.id).limit(limit + 1)

    rows = db.execute(stmt).scalars().all()
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        next_cursor = _encode_cursor(rows[-1])
    return Page(items=rows, next_cursor=next_cursor)


# ---- profile aggregation ----------------------------------------------------
def get_profile(
    db: Session, principal: Principal, employee_id: uuid.UUID
) -> EmployeeProfileData:
    employee = get_employee(db, principal, employee_id)
    obligations = db.execute(
        select(FinancialObligation).where(FinancialObligation.employee_id == employee_id)
    ).scalars().all()
    consents = db.execute(
        select(ConsentRecord).where(ConsentRecord.employee_id == employee_id)
    ).scalars().all()
    history = db.execute(
        select(EmploymentHistoryEvent)
        .where(EmploymentHistoryEvent.employee_id == employee_id)
        .order_by(EmploymentHistoryEvent.event_date.desc())
    ).scalars().all()
    return EmployeeProfileData(
        employee=employee, obligations=obligations, consents=consents, history=history
    )


# ---- employment history -----------------------------------------------------
def add_history_event(
    db: Session, principal: Principal, employee_id: uuid.UUID, raw: Dict[str, Any]
) -> EmploymentHistoryEvent:
    from App.Core.enums import EmploymentEventType

    employee = get_employee(db, principal, employee_id)
    try:
        event_type = EmploymentEventType(str(raw.get("event_type", "")).strip().lower())
    except ValueError:
        raise ValidationError(
            "event_type must be one of: %s"
            % ", ".join(m.value for m in EmploymentEventType)
        )
    try:
        event_date = datetime.date.fromisoformat(str(raw.get("event_date", "")).strip())
    except ValueError:
        raise ValidationError("event_date must be an ISO date (YYYY-MM-DD)")

    event = EmploymentHistoryEvent(
        company_id=employee.company_id,
        employee_id=employee.id,
        event_type=event_type,
        event_date=event_date,
        details_json=raw.get("details_json"),
    )
    db.add(event)
    db.flush()
    audit_service.record_event(
        db, company_id=employee.company_id, actor_user_id=principal.user_id,
        action=AuditAction.CREATE, entity_type="employment_history_event",
        entity_id=event.id, detail={"event": "history_event_added",
                                    "employee_id": str(employee.id)},
    )
    return event


def list_history(
    db: Session, principal: Principal, employee_id: uuid.UUID
) -> List[EmploymentHistoryEvent]:
    get_employee(db, principal, employee_id)  # ownership + existence
    return db.execute(
        select(EmploymentHistoryEvent)
        .where(EmploymentHistoryEvent.employee_id == employee_id)
        .order_by(EmploymentHistoryEvent.event_date.desc())
    ).scalars().all()
