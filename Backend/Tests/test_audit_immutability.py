"""Append-only gate: audit rows can be inserted and read, never updated or
deleted (blocked by both the missing grant and the trigger)."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from Tests.conftest import app_context, make_company


def _insert_audit(conn, company_id):
    row = conn.execute(
        text(
            "INSERT INTO audit_logs (company_id, action_type, entity_type) "
            "VALUES (:c, 'create', 'employee') RETURNING id"
        ),
        {"c": str(company_id)},
    ).first()
    return row[0]


def test_audit_insert_then_immutable(app_engine, migrate_engine):
    company = make_company(migrate_engine)

    with app_context(app_engine, company_id=company) as conn:
        audit_id = _insert_audit(conn, company)
        assert audit_id is not None

    # UPDATE must fail.
    with pytest.raises(DBAPIError):
        with app_context(app_engine, company_id=company) as conn:
            conn.execute(
                text("UPDATE audit_logs SET entity_type = 'tampered' WHERE id = :i"),
                {"i": str(audit_id)},
            )

    # DELETE must fail.
    with pytest.raises(DBAPIError):
        with app_context(app_engine, company_id=company) as conn:
            conn.execute(
                text("DELETE FROM audit_logs WHERE id = :i"), {"i": str(audit_id)}
            )

    # Row is still there and unchanged.
    with app_context(app_engine, company_id=company) as conn:
        val = conn.execute(
            text("SELECT entity_type FROM audit_logs WHERE id = :i"),
            {"i": str(audit_id)},
        ).scalar_one()
    assert val == "employee"
