"""Policy-rules DTOs.

The API speaks the *canonical* policy shape (the same keys as
``Core.policy_defaults.DEFAULT_POLICY``) — e.g. ``department_restrictions`` — and
the service maps those onto the ``*_json`` columns. Keeping one canonical
vocabulary means the version-controlled default, the publish API, and the engine
all read the same field names.

A published policy version is immutable: ``POST /policy`` never mutates a row, it
supersedes the active version with a new one (``version = max + 1``).
"""
import datetime
import decimal
import uuid
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict


class PolicyPublishRequest(BaseModel):
    """A partial policy update. Every field is optional; provided fields are
    overlaid on the currently-active version to form the new immutable version.
    Unknown fields are rejected so a typo cannot silently no-op a rule change."""

    model_config = ConfigDict(extra="forbid")

    max_advance_amount: Optional[decimal.Decimal] = None
    max_advance_pct_of_salary: Optional[float] = None
    min_tenure_months: Optional[int] = None
    max_repayment_period_months: Optional[int] = None
    max_deduction_pct_of_disposable_income: Optional[float] = None
    max_concurrent_advances: Optional[int] = None
    department_restrictions: Optional[Dict[str, Any]] = None
    role_restrictions: Optional[Dict[str, Any]] = None
    approval_hierarchy: Optional[Dict[str, Any]] = None
    manual_override: Optional[Dict[str, Any]] = None
    risk_classification_thresholds: Optional[Dict[str, Any]] = None
    approval_config: Optional[Dict[str, Any]] = None


class PolicyRead(BaseModel):
    """The canonical view of one immutable policy version."""

    model_config = ConfigDict(extra="ignore")

    id: uuid.UUID
    company_id: uuid.UUID
    version: int
    is_active: bool
    effective_from: datetime.datetime
    effective_to: Optional[datetime.datetime] = None

    max_advance_amount: Optional[decimal.Decimal] = None
    max_advance_pct_of_salary: Optional[float] = None
    min_tenure_months: Optional[int] = None
    max_repayment_period_months: Optional[int] = None
    max_deduction_pct_of_disposable_income: Optional[float] = None
    max_concurrent_advances: Optional[int] = None
    department_restrictions: Optional[Dict[str, Any]] = None
    role_restrictions: Optional[Dict[str, Any]] = None
    approval_hierarchy: Optional[Dict[str, Any]] = None
    manual_override: Optional[Dict[str, Any]] = None
    risk_classification_thresholds: Optional[Dict[str, Any]] = None
    approval_config: Optional[Dict[str, Any]] = None
