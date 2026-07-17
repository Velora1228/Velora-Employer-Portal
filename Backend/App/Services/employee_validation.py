"""The single source of truth for 'what a valid employee record is'.

Both ingestion paths — the single-record API write and each CSV row — run through
this module, so the two can never diverge. It is deliberately transport-agnostic
and coercion-friendly: inputs may arrive already-typed (API/Pydantic) or as raw
strings (CSV), and the coercers normalize both. It never touches the database.

``collect(...)`` never raises — it returns ``(normalized, errors)`` so the CSV
importer can report per-row problems. ``validate_or_raise(...)`` wraps it for the
API, raising a 422 ``ValidationError`` with structured field details.
"""
import datetime
import decimal
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from App.Core.enums import EmployeeStatus, EmploymentType
from App.Core.errors import ValidationError

MAX_STR = 120

# Fields a client/CSV may write, in canonical (snake_case) form. CSV headers must
# match these names. ``employee_external_id`` is the business key.
WRITABLE_FIELDS = (
    "employee_external_id",
    "date_of_joining",
    "employment_type",
    "job_role",
    "department",
    "work_location",
    "contract_end_date",
    "probation_status",
    "notice_flag",
    "resignation_date",
    "gross_salary",
    "net_salary",
    "status",
)
REQUIRED_ON_CREATE = ("employee_external_id", "date_of_joining", "employment_type")

_TRUE = {"true", "1", "yes", "y", "t"}
_FALSE = {"false", "0", "no", "n", "f", ""}


@dataclass
class FieldError:
    field: str
    message: str


def _err(errors: List[FieldError], field: str, message: str) -> None:
    errors.append(FieldError(field, message))


def _coerce_str(field, value, errors, *, max_len=MAX_STR) -> Optional[str]:
    if value is None:
        return None
    s = str(value).strip()
    if s == "":
        return None
    if len(s) > max_len:
        _err(errors, field, "exceeds max length %d" % max_len)
        return None
    return s


def _coerce_date(field, value, errors) -> Optional[datetime.date]:
    if value in (None, ""):
        return None
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value).strip())
    except ValueError:
        _err(errors, field, "must be an ISO date (YYYY-MM-DD)")
        return None


def _coerce_bool(field, value, errors) -> Optional[bool]:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in _TRUE:
        return True
    if s in _FALSE:
        return False
    _err(errors, field, "must be a boolean")
    return None


def _coerce_decimal(field, value, errors) -> Optional[decimal.Decimal]:
    if value in (None, ""):
        return None
    try:
        d = decimal.Decimal(str(value).strip())
    except (decimal.InvalidOperation, ValueError):
        _err(errors, field, "must be a number")
        return None
    if d < 0:
        _err(errors, field, "must not be negative")
        return None
    return d


def _coerce_enum(field, value, errors, enum_cls) -> Any:
    if value in (None, ""):
        return None
    raw = value.value if isinstance(value, enum_cls) else str(value).strip().lower()
    try:
        return enum_cls(raw)
    except ValueError:
        allowed = ", ".join(m.value for m in enum_cls)
        _err(errors, field, "must be one of: %s" % allowed)
        return None


def collect(raw: Dict[str, Any], *, partial: bool) -> Tuple[Dict[str, Any], List[FieldError]]:
    """Normalize + validate. ``partial=True`` for PATCH/updates (missing fields
    are skipped rather than required). Returns (normalized, errors)."""
    errors: List[FieldError] = []
    out: Dict[str, Any] = {}

    # Reject unknown keys early (typo protection for CSV headers / API bodies).
    for key in raw:
        if key not in WRITABLE_FIELDS:
            _err(errors, key, "unknown field")

    def provided(name):
        return name in raw and raw[name] not in (None, "")

    if not partial:
        for name in REQUIRED_ON_CREATE:
            if not provided(name):
                _err(errors, name, "is required")

    if provided("employee_external_id"):
        out["employee_external_id"] = _coerce_str(
            "employee_external_id", raw["employee_external_id"], errors)
    if provided("date_of_joining"):
        out["date_of_joining"] = _coerce_date("date_of_joining", raw["date_of_joining"], errors)
    if provided("employment_type"):
        out["employment_type"] = _coerce_enum(
            "employment_type", raw["employment_type"], errors, EmploymentType)
    for name in ("job_role", "department", "work_location"):
        if name in raw:
            out[name] = _coerce_str(name, raw[name], errors)
    if "contract_end_date" in raw:
        out["contract_end_date"] = _coerce_date("contract_end_date", raw["contract_end_date"], errors)
    if "resignation_date" in raw:
        out["resignation_date"] = _coerce_date("resignation_date", raw["resignation_date"], errors)
    for name in ("probation_status", "notice_flag"):
        if name in raw:
            out[name] = _coerce_bool(name, raw[name], errors)
    for name in ("gross_salary", "net_salary"):
        if name in raw:
            out[name] = _coerce_decimal(name, raw[name], errors)
    if provided("status"):
        out["status"] = _coerce_enum("status", raw["status"], errors, EmployeeStatus)

    _cross_field(out, errors)
    return out, errors


def _cross_field(out: Dict[str, Any], errors: List[FieldError]) -> None:
    """Coherence checks that span multiple fields (only when both are present)."""
    doj = out.get("date_of_joining")
    for later in ("contract_end_date", "resignation_date"):
        if doj and out.get(later) and out[later] < doj:
            _err(errors, later, "must not be before date_of_joining")
    gross, net = out.get("gross_salary"), out.get("net_salary")
    if gross is not None and net is not None and net > gross:
        _err(errors, "net_salary", "must not exceed gross_salary")


def validate_or_raise(raw: Dict[str, Any], *, partial: bool) -> Dict[str, Any]:
    """API entry point: normalized dict, or 422 with structured field errors."""
    normalized, errors = collect(raw, partial=partial)
    if errors:
        raise ValidationError(
            "employee validation failed",
            details={"errors": [{"field": e.field, "message": e.message} for e in errors]},
        )
    return normalized
