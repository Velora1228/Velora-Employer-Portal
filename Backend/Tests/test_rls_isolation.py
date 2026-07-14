"""RLS isolation gate: the database must refuse cross-tenant reads and writes."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from Tests.conftest import app_context, make_company, make_employee


def test_tenant_sees_only_its_own_rows(app_engine, migrate_engine):
    company_a = make_company(migrate_engine)
    company_b = make_company(migrate_engine)
    make_employee(migrate_engine, company_a, "A-emp")
    make_employee(migrate_engine, company_b, "B-emp")

    with app_context(app_engine, company_id=company_a) as conn:
        rows = conn.execute(text("SELECT employee_external_id FROM employees")).all()

    external_ids = {r[0] for r in rows}
    assert external_ids == {"A-emp"}, "tenant A must not see tenant B employees"


def test_no_context_sees_nothing(app_engine, migrate_engine):
    company_a = make_company(migrate_engine)
    make_employee(migrate_engine, company_a, "A-emp")

    # No company set and not super_admin -> default deny.
    with app_context(app_engine, company_id=None) as conn:
        rows = conn.execute(text("SELECT * FROM employees")).all()
    assert rows == []


def test_super_admin_sees_all(app_engine, migrate_engine):
    company_a = make_company(migrate_engine)
    company_b = make_company(migrate_engine)
    make_employee(migrate_engine, company_a, "A-emp")
    make_employee(migrate_engine, company_b, "B-emp")

    with app_context(app_engine, is_super=True) as conn:
        rows = conn.execute(text("SELECT employee_external_id FROM employees")).all()
    assert {r[0] for r in rows} == {"A-emp", "B-emp"}


def test_cannot_write_into_another_tenant(app_engine, migrate_engine):
    company_a = make_company(migrate_engine)
    company_b = make_company(migrate_engine)

    # Acting as tenant A, try to insert a row tagged for tenant B -> WITH CHECK.
    with pytest.raises(DBAPIError):
        with app_context(app_engine, company_id=company_a) as conn:
            conn.execute(
                text(
                    "INSERT INTO employees "
                    "(company_id, employee_external_id, date_of_joining, employment_type) "
                    "VALUES (:c, 'sneaky', '2024-01-01', 'full_time')"
                ),
                {"c": str(company_b)},
            )
