"""Single writer for the append-only audit trails.

Decision C: auth events reuse the existing ``AuditAction`` members with a
structured JSON ``detail`` payload (in ``audit_logs.request_context``) rather
than expanding the PG enum. ``event`` inside the payload distinguishes
login_success / login_failed / logout / password_reset / mfa_enrolled / etc.

Known limitation (documented, not a scope change): ``audit_logs`` is
``TenantScoped`` (``company_id NOT NULL``), so events for the tenant-less
``super_admin`` cannot be written here. Those are skipped rather than failing the
operation; platform-level auditing for super_admin would need a nullable
company_id or a separate ``platform_audit`` table — deferred beyond M2.
"""
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from App.Core.enums import AuditAction


def record_event(
    db: Session,
    *,
    company_id: Optional[uuid.UUID],
    action: AuditAction,
    entity_type: str,
    actor_user_id: Optional[uuid.UUID] = None,
    entity_id: Optional[uuid.UUID] = None,
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    """Append an audit_logs row within the caller's transaction.

    No-ops when ``company_id`` is None (tenant-less super_admin) — see module doc.
    Uses ``request_context`` JSONB for the structured detail payload.
    """
    if company_id is None:
        return
    db.execute(
        text(
            "INSERT INTO audit_logs "
            "(company_id, actor_user_id, action_type, entity_type, entity_id, request_context) "
            "VALUES (:c, :a, :act, :et, :eid, CAST(:ctx AS jsonb))"
        ),
        {
            "c": str(company_id),
            "a": str(actor_user_id) if actor_user_id else None,
            "act": action.value,
            "et": entity_type,
            "eid": str(entity_id) if entity_id else None,
            "ctx": _json(detail or {}),
        },
    )


def record_access(
    db: Session,
    *,
    company_id: Optional[uuid.UUID],
    accessed_entity_type: str,
    actor_user_id: Optional[uuid.UUID] = None,
    accessed_entity_id: Optional[uuid.UUID] = None,
    sensitive_categories: Optional[List[str]] = None,
    access_context: Optional[str] = None,
) -> None:
    """Append an access_audit row (sensitive-read log) within the transaction."""
    if company_id is None:
        return
    db.execute(
        text(
            "INSERT INTO access_audit "
            "(company_id, actor_user_id, accessed_entity_type, accessed_entity_id, "
            " sensitive_categories, access_context) "
            "VALUES (:c, :a, :et, :eid, :cats, :ctx)"
        ),
        {
            "c": str(company_id),
            "a": str(actor_user_id) if actor_user_id else None,
            "et": accessed_entity_type,
            "eid": str(accessed_entity_id) if accessed_entity_id else None,
            "cats": sensitive_categories,
            "ctx": access_context,
        },
    )


def _json(payload: Dict[str, Any]) -> str:
    import json

    return json.dumps(payload, default=str)
