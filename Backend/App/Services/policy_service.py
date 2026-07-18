"""Versioned company policy: provisioning, reads, and immutable publishing.

A company's policy lives in ``policy_rules`` as an append-only version chain: one
active row plus superseded history. Nothing is ever mutated in place — publishing
a change writes ``version = max + 1``, marks it active, and stamps the prior
active row's ``effective_to``. A recommendation always references the exact
``policy_rules`` row that was active when it was made, so any past decision stays
reproducible even after the rules change.

Runs in the caller's tenant-scoped session (RLS confines every read/write to the
caller's company). ``provision_default_policy`` is the one exception: it is called
during company creation by super_admin (whose session bypasses RLS), so it passes
``company_id`` explicitly.
"""
import datetime
import uuid
from typing import Any, Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import AuditAction
from App.Core.errors import ConflictError, NotFoundError, ValidationError
from App.Core.policy_defaults import DEFAULT_POLICY
from App.Db.models import PolicyRules
from App.Services import audit_service

# Canonical policy keys (as in DEFAULT_POLICY) -> the JSONB columns they map to.
_JSON_FIELDS: Dict[str, str] = {
    "department_restrictions": "department_restrictions_json",
    "role_restrictions": "role_restrictions_json",
    "approval_hierarchy": "approval_hierarchy_json",
    "manual_override": "manual_override_json",
    "risk_classification_thresholds": "risk_classification_thresholds_json",
    "approval_config": "approval_config_json",
}
_SCALAR_FIELDS = (
    "max_advance_amount",
    "max_advance_pct_of_salary",
    "min_tenure_months",
    "max_repayment_period_months",
    "max_deduction_pct_of_disposable_income",
    "max_concurrent_advances",
)
_PCT_FIELDS = ("max_advance_pct_of_salary", "max_deduction_pct_of_disposable_income")
_NONNEG_INT_FIELDS = ("min_tenure_months", "max_concurrent_advances")
_POSITIVE_INT_FIELDS = ("max_repayment_period_months",)


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


# ---- canonical <-> column mapping -------------------------------------------
def _policy_column_kwargs(body: Dict[str, Any]) -> Dict[str, Any]:
    """Translate a canonical policy dict into ``PolicyRules`` column kwargs."""
    kwargs: Dict[str, Any] = {}
    for field in _SCALAR_FIELDS:
        if field in body:
            kwargs[field] = body[field]
    for canonical, column in _JSON_FIELDS.items():
        if canonical in body:
            kwargs[column] = body[canonical]
    return kwargs


def serialize_policy(policy: PolicyRules) -> Dict[str, Any]:
    """The canonical dict view of a policy row (API responses + engine inputs)."""
    data: Dict[str, Any] = {
        "id": policy.id,
        "company_id": policy.company_id,
        "version": policy.version,
        "is_active": policy.is_active,
        "effective_from": policy.effective_from,
        "effective_to": policy.effective_to,
    }
    for field in _SCALAR_FIELDS:
        data[field] = getattr(policy, field)
    for canonical, column in _JSON_FIELDS.items():
        data[canonical] = getattr(policy, column)
    return data


# ---- validation -------------------------------------------------------------
def _validate_policy_body(body: Dict[str, Any]) -> None:
    errors: Dict[str, str] = {}
    for field in _PCT_FIELDS:
        v = body.get(field)
        if v is not None and not (0 <= float(v) <= 1):
            errors[field] = "must be a fraction between 0 and 1"
    if body.get("max_advance_amount") is not None and float(body["max_advance_amount"]) < 0:
        errors["max_advance_amount"] = "must be >= 0"
    for field in _NONNEG_INT_FIELDS:
        v = body.get(field)
        if v is not None and int(v) < 0:
            errors[field] = "must be >= 0"
    for field in _POSITIVE_INT_FIELDS:
        v = body.get(field)
        if v is not None and int(v) < 1:
            errors[field] = "must be >= 1"
    for canonical in _JSON_FIELDS:
        v = body.get(canonical)
        if v is not None and not isinstance(v, dict):
            errors[canonical] = "must be an object"
    if errors:
        raise ValidationError("invalid policy", details={"fields": errors})


# ---- provisioning -----------------------------------------------------------
def provision_default_policy(
    db: Session,
    company_id: uuid.UUID,
    *,
    created_by: Optional[uuid.UUID] = None,
) -> PolicyRules:
    """Write ``DEFAULT_POLICY`` as version 1 for a new company. Idempotent: if a
    version already exists for the company, the current active row is returned
    unchanged (so re-running onboarding never duplicates or errors)."""
    existing = db.execute(
        select(PolicyRules)
        .where(PolicyRules.company_id == company_id)
        .order_by(PolicyRules.version.desc())
    ).scalars().first()
    if existing is not None:
        return existing

    policy = PolicyRules(
        company_id=company_id,
        version=1,
        is_active=True,
        effective_from=_now(),
        created_by=created_by,
        **_policy_column_kwargs(DEFAULT_POLICY),
    )
    try:
        with db.begin_nested():
            db.add(policy)
            db.flush()
    except IntegrityError:
        # Lost a race on the unique (company_id, version) key — return the winner.
        return db.execute(
            select(PolicyRules)
            .where(PolicyRules.company_id == company_id, PolicyRules.version == 1)
        ).scalar_one()
    audit_service.record_event(
        db, company_id=company_id, actor_user_id=created_by,
        action=AuditAction.POLICY_CHANGE, entity_type="policy_rules",
        entity_id=policy.id, detail={"event": "policy_provisioned", "version": 1},
    )
    return policy


# ---- reads ------------------------------------------------------------------
def get_active_policy(db: Session, principal: Optional[Principal] = None) -> PolicyRules:
    """The single active policy in the current RLS scope. Raises if none exists
    (a company must be onboarded before its employees can be assessed)."""
    policy = db.execute(
        select(PolicyRules).where(PolicyRules.is_active.is_(True))
    ).scalar_one_or_none()
    if policy is None:
        raise NotFoundError("no active policy for this company")
    return policy


# ---- publishing a new immutable version -------------------------------------
def publish_policy(db: Session, principal: Principal, raw: Dict[str, Any]) -> PolicyRules:
    """Supersede the active policy with a new version. ``raw`` is a partial
    canonical policy; provided fields overlay the current active version."""
    current = get_active_policy(db, principal)
    merged = {k: v for k, v in serialize_policy(current).items()
              if k not in ("id", "company_id", "version", "is_active",
                            "effective_from", "effective_to")}
    for key, value in raw.items():
        if value is not None:
            merged[key] = value
    _validate_policy_body(merged)

    next_version = (db.execute(
        select(func.max(PolicyRules.version)).where(
            PolicyRules.company_id == current.company_id
        )
    ).scalar_one() or 0) + 1

    now = _now()
    current.is_active = False
    current.effective_to = now
    new_policy = PolicyRules(
        company_id=current.company_id,
        version=next_version,
        is_active=True,
        effective_from=now,
        created_by=principal.user_id,
        **_policy_column_kwargs(merged),
    )
    try:
        with db.begin_nested():
            db.add(new_policy)
            db.flush()
    except IntegrityError:
        raise ConflictError("a concurrent policy change won; retry")
    audit_service.record_event(
        db, company_id=current.company_id, actor_user_id=principal.user_id,
        action=AuditAction.POLICY_CHANGE, entity_type="policy_rules",
        entity_id=new_policy.id,
        detail={"event": "policy_published", "version": next_version,
                "supersedes": current.version, "fields": sorted(raw.keys())},
    )
    return new_policy
