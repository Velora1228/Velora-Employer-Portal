"""Salary-advance request intake, retrieval, and the human-decision workflow.

Runs in the caller's tenant-scoped session (RLS confines everything to the
caller's company). Two rules sit on top of tenancy:

* **Ownership** — a bare ``employee`` may create only for their own record and
  read only their own requests (matched via the ``employee_id`` token claim);
  reviewers (HR/finance/admin/compliance) see the whole tenant queue.
* **Engine authority** — intake persists only what the client stated; the
  recommended amount/period/schedule are produced by the engine and the final
  amounts only by a human decision. Clients never write those fields.

The engine (``engine_service``) is invoked by the API layer immediately after
``create_request`` so a fresh request is assessed synchronously and atomically;
keeping that call out of this module preserves a clean dependency direction
(engine depends on request data, not the reverse).
"""
import base64
import datetime
import decimal
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import (
    AuditAction,
    EmployeeStatus,
    HumanDecision,
    ObligationStatus,
    ObligationType,
    RepaymentStatus,
    RequestStatus,
    UserRole,
)
from App.Core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from App.Db.models import (
    Employee,
    FinancialObligation,
    Recommendation,
    RepaymentRecord,
    SalaryAdvanceRequest,
)
from App.Services import audit_service

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200
_CENTS = decimal.Decimal("0.01")

_VALID_ACTIONS = ("approve", "modify", "reject")


@dataclass
class RequestQuery:
    status: Optional[RequestStatus] = None
    employee_id: Optional[uuid.UUID] = None
    limit: int = DEFAULT_PAGE_SIZE
    cursor: Optional[str] = None


@dataclass
class RequestPage:
    items: List[SalaryAdvanceRequest]
    next_cursor: Optional[str]


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _tenant(principal: Principal) -> uuid.UUID:
    if principal.company_id is None:
        raise ValidationError("advance-request operations require a tenant context")
    return principal.company_id


def _encode_cursor(req: SalaryAdvanceRequest) -> str:
    raw = "%s|%s" % (req.created_at.isoformat(), req.id)
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor: str) -> Tuple[datetime.datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        ts, _, ident = raw.partition("|")
        return datetime.datetime.fromisoformat(ts), uuid.UUID(ident)
    except (ValueError, TypeError):
        raise ValidationError("invalid pagination cursor")


def _resolve_target_employee(
    db: Session, principal: Principal, raw: Dict[str, Any]
) -> Employee:
    """Determine and validate the employee a request is for."""
    if principal.role == UserRole.EMPLOYEE:
        if principal.employee_id is None:
            raise ValidationError("this account is not linked to an employee record")
        # A bare employee may only request for themselves; a body employee_id that
        # names anyone else is rejected (never silently honored).
        body_eid = raw.get("employee_id")
        if body_eid is not None and uuid.UUID(str(body_eid)) != principal.employee_id:
            raise ValidationError("employees may only request for their own record")
        target_id = principal.employee_id
    else:
        target_id = raw.get("employee_id")
        if target_id is None:
            raise ValidationError(
                "employee_id is required", details={"fields": {"employee_id": "required"}}
            )
        target_id = uuid.UUID(str(target_id))

    employee = db.execute(
        select(Employee).where(Employee.id == target_id)
    ).scalar_one_or_none()
    if employee is None:
        raise NotFoundError("employee not found")
    if employee.status != EmployeeStatus.ACTIVE:
        raise ValidationError("advances are only available to active employees")
    return employee


# ---- intake -----------------------------------------------------------------
def create_request(
    db: Session, principal: Principal, raw: Dict[str, Any]
) -> SalaryAdvanceRequest:
    """Persist a new advance request in ``pending_assessment``. The engine is run
    by the caller (API layer) immediately afterward, in the same transaction."""
    company_id = _tenant(principal)
    employee = _resolve_target_employee(db, principal, raw)

    amount = raw.get("requested_amount")
    period = raw.get("requested_period_months")
    if amount is None or float(amount) <= 0:
        raise ValidationError("requested_amount must be greater than 0",
                              details={"fields": {"requested_amount": "must be > 0"}})
    if period is None or int(period) < 1:
        raise ValidationError("requested_period_months must be at least 1",
                              details={"fields": {"requested_period_months": "must be >= 1"}})

    request = SalaryAdvanceRequest(
        company_id=company_id,
        employee_id=employee.id,
        requested_amount=amount,
        requested_period_months=int(period),
        purpose=raw.get("purpose"),
        urgency=raw.get("urgency"),
        preferred_schedule_json=raw.get("preferred_schedule"),
        status=RequestStatus.PENDING_ASSESSMENT,
    )
    db.add(request)
    db.flush()
    audit_service.record_event(
        db, company_id=company_id, actor_user_id=principal.user_id,
        action=AuditAction.CREATE, entity_type="salary_advance_request",
        entity_id=request.id,
        detail={"event": "request_created", "employee_id": str(employee.id),
                "requested_amount": str(amount), "requested_period_months": int(period)},
    )
    return request


# ---- reads ------------------------------------------------------------------
def _enforce_request_ownership(principal: Principal, req: SalaryAdvanceRequest) -> None:
    if principal.role == UserRole.EMPLOYEE and req.employee_id != principal.employee_id:
        # Do not reveal that another tenant-mate's request exists.
        raise NotFoundError("request not found")


def get_request(
    db: Session, principal: Principal, request_id: uuid.UUID
) -> SalaryAdvanceRequest:
    req = db.execute(
        select(SalaryAdvanceRequest).where(SalaryAdvanceRequest.id == request_id)
    ).scalar_one_or_none()
    if req is None:
        raise NotFoundError("request not found")
    _enforce_request_ownership(principal, req)
    return req


def list_requests(
    db: Session, principal: Principal, query: RequestQuery
) -> RequestPage:
    stmt = select(SalaryAdvanceRequest)
    # Employees are confined to their own requests; reviewers see the tenant queue.
    if principal.role == UserRole.EMPLOYEE:
        if principal.employee_id is None:
            return RequestPage(items=[], next_cursor=None)
        stmt = stmt.where(SalaryAdvanceRequest.employee_id == principal.employee_id)
    elif query.employee_id is not None:
        stmt = stmt.where(SalaryAdvanceRequest.employee_id == query.employee_id)

    if query.status is not None:
        stmt = stmt.where(SalaryAdvanceRequest.status == query.status)

    limit = max(1, min(query.limit or DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE))
    if query.cursor:
        c_ts, c_id = _decode_cursor(query.cursor)
        stmt = stmt.where(
            tuple_(SalaryAdvanceRequest.created_at, SalaryAdvanceRequest.id)
            > tuple_(c_ts, c_id)
        )
    stmt = stmt.order_by(
        SalaryAdvanceRequest.created_at, SalaryAdvanceRequest.id
    ).limit(limit + 1)

    rows = db.execute(stmt).scalars().all()
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        next_cursor = _encode_cursor(rows[-1])
    return RequestPage(items=rows, next_cursor=next_cursor)


def get_recommendation(
    db: Session, principal: Principal, request_id: uuid.UUID
) -> Optional[Recommendation]:
    """The recommendation for a request, with the same ownership scoping as the
    request itself (an employee sees only their own)."""
    get_request(db, principal, request_id)  # ownership + existence gate
    return db.execute(
        select(Recommendation).where(Recommendation.request_id == request_id)
    ).scalar_one_or_none()


# ---- human decision / override ----------------------------------------------
def _money(value: Any) -> decimal.Decimal:
    return decimal.Decimal(str(value)).quantize(_CENTS, rounding=decimal.ROUND_HALF_UP)


def _first_of_month_ahead(n: int) -> datetime.date:
    t = datetime.date.today()
    m = t.month - 1 + n
    return datetime.date(t.year + m // 12, m % 12 + 1, 1)


def _materialize_repayments(
    db: Session, rec: Recommendation, amount: decimal.Decimal, period: int
) -> None:
    """Create the scheduled installment rows for an approved advance. Equal
    monthly amounts; the final installment absorbs the rounding remainder."""
    per = _money(amount / period)
    running = decimal.Decimal("0")
    for n in range(1, period + 1):
        due = per if n < period else (amount - running)
        running += due
        db.add(RepaymentRecord(
            company_id=rec.company_id, recommendation_id=rec.id,
            installment_number=n, due_date=_first_of_month_ahead(n),
            amount_due=due, status=RepaymentStatus.SCHEDULED,
        ))


def _create_advance_obligation(
    db: Session, rec: Recommendation, employee_id: uuid.UUID,
    amount: decimal.Decimal, period: int,
) -> None:
    """Record the approved advance as an active obligation, wired back to the
    recommendation that created it — so the next request's affordability check
    sees this in-flight advance (closes the affordability loop)."""
    db.add(FinancialObligation(
        company_id=rec.company_id, employee_id=employee_id,
        obligation_type=ObligationType.PRIOR_ADVANCE,
        source_recommendation_id=rec.id,
        outstanding_balance=amount,
        monthly_deduction=_money(amount / period),
        status=ObligationStatus.ACTIVE,
    ))


def decide(
    db: Session, principal: Principal, request_id: uuid.UUID, raw: Dict[str, Any]
) -> Recommendation:
    """Apply a reviewer's binding decision to a ready-for-review request."""
    action = str(raw.get("action", "")).strip().lower()
    if action not in _VALID_ACTIONS:
        raise ValidationError("action must be one of: %s" % ", ".join(_VALID_ACTIONS))

    req = db.execute(
        select(SalaryAdvanceRequest).where(SalaryAdvanceRequest.id == request_id)
    ).scalar_one_or_none()
    if req is None:
        raise NotFoundError("request not found")
    rec = db.execute(
        select(Recommendation).where(Recommendation.request_id == request_id)
    ).scalar_one_or_none()
    if rec is None:
        raise NotFoundError("request has not been assessed")
    if rec.status != RequestStatus.READY_FOR_REVIEW:
        raise ConflictError("request is not awaiting a decision")

    reason = (raw.get("reason") or "").strip() or None
    now = _now()

    if action == "reject":
        if reason is None:
            raise ValidationError("a reason is required to reject")
        rec.human_decision = HumanDecision.REJECTED
        rec.status = RequestStatus.REJECTED
        req.status = RequestStatus.REJECTED
        _stamp_decision(rec, principal, now, reason, override=False)
        _audit_decision(db, rec, principal, AuditAction.DECISION, "rejected", reason)
        return rec

    # approve / modify both grant an advance -> compute the final terms.
    if action == "approve":
        final_amount = _money(rec.recommended_amount or 0)
        final_period = int(rec.recommended_period_months or 0)
    else:  # modify
        if raw.get("final_amount") is None or raw.get("final_period_months") is None:
            raise ValidationError(
                "modify requires final_amount and final_period_months")
        final_amount = _money(raw["final_amount"])
        final_period = int(raw["final_period_months"])
        if reason is None:
            raise ValidationError("a reason is required to modify")

    if final_amount <= 0 or final_period < 1:
        raise ValidationError("final amount and period must be positive")

    # An override is a decision that grants MORE than the engine judged affordable.
    rec_amount = _money(rec.recommended_amount or 0)
    rec_period = int(rec.recommended_period_months or 0)
    is_override = final_amount > rec_amount or final_period > rec_period
    if is_override:
        _authorize_override(db, principal, rec, reason)

    _create_advance_obligation(db, rec, req.employee_id, final_amount, final_period)
    _materialize_repayments(db, rec, final_amount, final_period)
    db.flush()  # autoflush is off; make the new rows visible within this txn

    rec.human_decision = (
        HumanDecision.APPROVED if action == "approve" else HumanDecision.MODIFIED)
    rec.status = (
        RequestStatus.APPROVED if action == "approve" else RequestStatus.MODIFIED_APPROVED)
    req.status = rec.status
    rec.final_amount = final_amount
    rec.final_period_months = final_period
    _stamp_decision(rec, principal, now, reason, override=is_override)
    _audit_decision(
        db, rec, principal,
        AuditAction.OVERRIDE if is_override else AuditAction.DECISION,
        rec.human_decision.value, reason,
    )
    return rec


def _stamp_decision(rec, principal, now, reason, *, override):
    rec.human_decision_by = principal.user_id
    rec.human_decision_at = now
    rec.override_flag = override
    rec.decision_reason = reason


def _authorize_override(db: Session, principal: Principal, rec, reason) -> None:
    """An override must be permitted by the active policy's manual_override rule."""
    from App.Services import policy_service

    policy = policy_service.get_active_policy(db, principal)
    cfg = policy.manual_override_json or {}
    if cfg.get("requires_reason", True) and not reason:
        raise ValidationError("an override requires a reason")
    if principal.is_super_admin:
        return  # platform role is never gated by tenant role lists
    allowed = cfg.get("allowed_roles")
    if allowed is not None and principal.role.value not in allowed:
        raise PermissionDenied("your role may not override the recommended terms")


def _audit_decision(db, rec, principal, action, outcome, reason) -> None:
    audit_service.record_event(
        db, company_id=rec.company_id, actor_user_id=principal.user_id,
        action=action, entity_type="recommendation", entity_id=rec.id,
        detail={"event": "human_decision", "outcome": outcome,
                "override": bool(rec.override_flag), "reason": reason,
                "final_amount": str(rec.final_amount) if rec.final_amount else None,
                "final_period_months": rec.final_period_months},
    )
