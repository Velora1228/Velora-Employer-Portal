"""Protected-attribute lockout: monitor rows are invisible to normal (model/
recommendation) code paths and visible only under bias_audit/compliance."""
from sqlalchemy import text

from Tests.conftest import app_context, make_company, make_employee


def _seed_monitor(migrate_engine, company_id, employee_id):
    with migrate_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO employee_monitor_attributes "
                "(company_id, employee_id, age_band, gender) "
                "VALUES (:c, :e, '30-39', 'F')"
            ),
            {"c": str(company_id), "e": str(employee_id)},
        )


def test_monitor_hidden_in_normal_context(app_engine, migrate_engine):
    company = make_company(migrate_engine)
    employee = make_employee(migrate_engine, company)
    _seed_monitor(migrate_engine, company, employee)

    # Normal tenant context, no access_context -> must see nothing.
    with app_context(app_engine, company_id=company) as conn:
        rows = conn.execute(
            text("SELECT * FROM employee_monitor_attributes")
        ).all()
    assert rows == [], "recommendation/ML path must not read protected attributes"


def test_monitor_visible_under_bias_audit(app_engine, migrate_engine):
    company = make_company(migrate_engine)
    employee = make_employee(migrate_engine, company)
    _seed_monitor(migrate_engine, company, employee)

    with app_context(
        app_engine, company_id=company, access_context="bias_audit"
    ) as conn:
        rows = conn.execute(
            text("SELECT age_band FROM employee_monitor_attributes")
        ).all()
    assert {r[0] for r in rows} == {"30-39"}
