"""Compliance / bias-audit endpoints (/api/v1/compliance).

These are the ONLY routes that request an ``access_context``. Requiring
``MONITOR_READ`` causes ``Deps`` to open the session with
``access_context='compliance'`` (and to write an ``access_audit`` row), which is
what the M1 ``monitor_read`` RLS policy needs to expose protected-characteristic
data. Any role without ``MONITOR_READ`` (including ``company_admin``) is denied
at the permission gate; even if it weren't, RLS would still hide the rows.
"""
import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import text

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission

router = APIRouter(prefix="/compliance", tags=["compliance"])


@router.get("/monitor-attributes/{employee_id}")
def read_monitor_attributes(
    employee_id: uuid.UUID,
    caller: Caller = Depends(
        require(Permission.MONITOR_READ, audit_entity="employee_monitor_attributes")
    ),
) -> List[Dict[str, Any]]:
    rows = caller.db.execute(
        text(
            "SELECT id, employee_id FROM employee_monitor_attributes "
            "WHERE employee_id = :eid"
        ),
        {"eid": str(employee_id)},
    ).mappings().all()
    return [dict(r) for r in rows]
