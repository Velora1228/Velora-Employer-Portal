"""Synchronous, size-capped CSV employee import.

Semantics (chosen for a financial data source): **validate-all-then-apply,
atomically**. Every row is validated first; if *any* row fails, nothing is
written and the caller gets a precise per-row report to fix and re-upload.
Because writes are upserts keyed on ``(company_id, employee_external_id)``,
re-uploading a corrected file is idempotent — no duplicates, no half-loaded
state for the engine to later trip over.

Deliberately synchronous with a hard row cap. The public surface
(``import_employees``) is a plain function so a future async/background worker can
sit behind the same call without changing the API contract.
"""
import csv
import io
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import AuditAction
from App.Services import audit_service, employee_service
from App.Services import employee_validation as ev

MAX_ROWS = 5000


@dataclass
class RowResult:
    row_number: int                      # 1-based data row (excludes header)
    status: str                          # created | updated | failed
    employee_external_id: Optional[str] = None
    errors: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class ImportReport:
    total_rows: int
    created: int
    updated: int
    failed: int
    applied: bool                        # whether the batch was committed
    file_errors: List[str] = field(default_factory=list)
    rows: List[RowResult] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def _decode(content: bytes) -> Optional[str]:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def import_employees(db: Session, principal: Principal, content: bytes) -> ImportReport:
    text = _decode(content)
    if text is None:
        return ImportReport(0, 0, 0, 0, False, file_errors=["file must be UTF-8 encoded"])

    reader = csv.DictReader(io.StringIO(text), restkey="__extra__", restval="")
    headers = [h.strip() for h in (reader.fieldnames or [])]

    file_errors: List[str] = []
    if not headers:
        file_errors.append("file is empty or has no header row")
    unknown = [h for h in headers if h and h not in ev.WRITABLE_FIELDS]
    if unknown:
        file_errors.append("unknown column(s): %s" % ", ".join(sorted(unknown)))
    if file_errors:
        return ImportReport(0, 0, 0, 0, False, file_errors=file_errors)

    # Materialize + cap.
    raw_rows = list(reader)
    if len(raw_rows) > MAX_ROWS:
        return ImportReport(
            len(raw_rows), 0, 0, 0, False,
            file_errors=["too many rows: %d (max %d)" % (len(raw_rows), MAX_ROWS)],
        )
    if not raw_rows:
        return ImportReport(0, 0, 0, 0, False, file_errors=["no data rows"])

    # ---- Pass 1: validate everything, detect in-file duplicate keys ----------
    results: List[RowResult] = []
    normalized_rows: List[Optional[Dict]] = []
    seen_keys: Dict[str, int] = {}
    any_failed = False

    for idx, raw in enumerate(raw_rows, start=1):
        row_errors: List[Dict[str, str]] = []
        # Ragged rows (more values than headers) are a structural error.
        if raw.pop("__extra__", None):
            row_errors.append({"field": "__row__", "message": "too many columns"})
        clean = {k: v for k, v in raw.items() if k in ev.WRITABLE_FIELDS}

        normalized, errors = ev.collect(clean, partial=False)
        row_errors.extend({"field": e.field, "message": e.message} for e in errors)

        ext = normalized.get("employee_external_id") or (clean.get("employee_external_id") or "").strip()
        if ext:
            if ext in seen_keys:
                row_errors.append({
                    "field": "employee_external_id",
                    "message": "duplicate of row %d in this file" % seen_keys[ext],
                })
            else:
                seen_keys[ext] = idx

        if row_errors:
            any_failed = True
            normalized_rows.append(None)
            results.append(RowResult(idx, "failed", ext or None, row_errors))
        else:
            normalized_rows.append(clean)
            results.append(RowResult(idx, "pending", ext))

    total = len(raw_rows)
    if any_failed:
        failed = sum(1 for r in results if r.status == "failed")
        return ImportReport(total, 0, 0, failed, False, rows=results)

    # ---- Pass 2: apply atomically (all rows already validated) ---------------
    created = updated = 0
    for result, clean in zip(results, normalized_rows):
        _, was_created = employee_service.upsert_employee(db, principal, clean)
        result.status = "created" if was_created else "updated"
        created += 1 if was_created else 0
        updated += 0 if was_created else 1

    audit_service.record_event(
        db, company_id=principal.company_id, actor_user_id=principal.user_id,
        action=AuditAction.INGEST, entity_type="employee",
        detail={"event": "csv_import", "total": total, "created": created, "updated": updated},
    )
    return ImportReport(total, created, updated, 0, True, rows=results)
