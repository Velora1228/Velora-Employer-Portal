"""Reproducible local/demo seed — the whole dev world in one idempotent command.

Rebuilds the state the app was previously populated with out of band (which made
a lost dev database unrecoverable):

  · platform super_admin        admin@velora.dev
  · demo tenant                 "Northwind Traders"
  · that tenant's company_admin  admin@northwind.dev
  · a 32-employee roster         NW-0001 .. NW-0032 (deterministic attributes)
  · employee self-service logins (via seed_demo_employees)

Everything here is committed and deterministic, so `python -m App.Scripts.seed_demo`
always reproduces the same baseline. DEV/DEMO ONLY. Idempotent: existing rows are
left untouched, never duplicated or mutated. Runs as the velora_migrate role
(BYPASSRLS), like the Alembic seed, so RLS never blocks the inserts.

Usage (from Backend/ with the venv active):

    python -m App.Scripts.seed_demo
"""
import datetime
from typing import Dict, List

import sqlalchemy as sa
from sqlalchemy import create_engine

from App.Core.config import settings
from App.Core.security import hash_password
from App.Scripts import seed_demo_employees

SUPER_ADMIN_EMAIL = "admin@velora.dev"
COMPANY_NAME = seed_demo_employees.COMPANY_NAME  # "Northwind Traders"
COMPANY_ADMIN_EMAIL = "admin@northwind.dev"
PASSWORD = seed_demo_employees.DEMO_PASSWORD  # "Test1234!"
EMPLOYEE_COUNT = 32

# Deterministic roster variety (cycled by index) so downstream surfaces
# (roster, portfolio, recommendations) see realistic spread without randomness.
_DEPARTMENTS = ["Sales", "Operations", "Finance", "Engineering",
                "Marketing", "People", "Support", "Legal"]
_ROLES = ["Account Executive", "Analyst", "Coordinator", "Engineer",
          "Manager", "Specialist", "Associate", "Team Lead"]
_LOCATIONS = ["Remote", "Headquarters", "Field"]
_EMPLOYMENT = ["full_time", "full_time", "full_time", "contract", "part_time"]
# A minority are not active, mirroring the original roster (e.g. NW-0005).
_INACTIVE = {5, 16, 27}
_ARCHIVED = {31}


def _employee_row(i: int) -> Dict:
    """Deterministic attributes for employee NW-000i (1-based)."""
    gross = 60000 + (i % 10) * 6000
    status = "active"
    if i in _ARCHIVED:
        status = "archived"
    elif i in _INACTIVE:
        status = "inactive"
    return {
        "external_id": "NW-%04d" % i,
        "date_of_joining": datetime.date(2021 + (i % 4), 1 + (i % 12), 1 + (i % 28)),
        "employment_type": _EMPLOYMENT[i % len(_EMPLOYMENT)],
        "status": status,
        "job_role": _ROLES[i % len(_ROLES)],
        "department": _DEPARTMENTS[i % len(_DEPARTMENTS)],
        "work_location": _LOCATIONS[i % len(_LOCATIONS)],
        "probation_status": i % 7 == 0,
        "gross_salary": gross,
        "net_salary": round(gross * 0.78, 2),
    }


def seed() -> None:
    engine = create_engine(settings.migrate_database_url, future=True)
    pw_hash = hash_password(PASSWORD)

    with engine.begin() as conn:
        # 1) Platform super_admin (company_id NULL; guarded by the users CHECK).
        if conn.execute(
            sa.text("SELECT 1 FROM users WHERE email = :e"), {"e": SUPER_ADMIN_EMAIL}
        ).first() is None:
            conn.execute(
                sa.text(
                    "INSERT INTO users (email, password_hash, role, is_active, "
                    " must_reset_password, mfa_enabled) "
                    "VALUES (:e, :h, 'super_admin', true, false, false)"
                ),
                {"e": SUPER_ADMIN_EMAIL, "h": pw_hash},
            )
            print("  · super_admin      CREATED %s / %s" % (SUPER_ADMIN_EMAIL, PASSWORD))
        else:
            print("  · super_admin      exists (%s)" % SUPER_ADMIN_EMAIL)

        # 2) Demo tenant.
        company_id = conn.execute(
            sa.text("SELECT id FROM companies WHERE name = :n"), {"n": COMPANY_NAME}
        ).scalar_one_or_none()
        if company_id is None:
            company_id = conn.execute(
                sa.text("INSERT INTO companies (name) VALUES (:n) RETURNING id"),
                {"n": COMPANY_NAME},
            ).scalar_one()
            print("  · company          CREATED %s (%s)" % (COMPANY_NAME, company_id))
        else:
            print("  · company          exists %s (%s)" % (COMPANY_NAME, company_id))

        # 3) Tenant company_admin.
        if conn.execute(
            sa.text("SELECT 1 FROM users WHERE email = :e"), {"e": COMPANY_ADMIN_EMAIL}
        ).first() is None:
            conn.execute(
                sa.text(
                    "INSERT INTO users (email, password_hash, role, company_id, "
                    " is_active, must_reset_password, mfa_enabled) "
                    "VALUES (:e, :h, 'company_admin', :c, true, false, false)"
                ),
                {"e": COMPANY_ADMIN_EMAIL, "h": pw_hash, "c": company_id},
            )
            print("  · company_admin    CREATED %s / %s" % (COMPANY_ADMIN_EMAIL, PASSWORD))
        else:
            print("  · company_admin    exists (%s)" % COMPANY_ADMIN_EMAIL)

        # 4) Employee roster (idempotent on the (company, external_id) unique key).
        created = 0
        for i in range(1, EMPLOYEE_COUNT + 1):
            row = _employee_row(i)
            if conn.execute(
                sa.text(
                    "SELECT 1 FROM employees "
                    "WHERE company_id = :c AND employee_external_id = :x"
                ),
                {"c": company_id, "x": row["external_id"]},
            ).first() is not None:
                continue
            conn.execute(
                sa.text(
                    "INSERT INTO employees "
                    "(company_id, employee_external_id, date_of_joining, "
                    " employment_type, status, job_role, department, work_location, "
                    " probation_status, gross_salary, net_salary) "
                    "VALUES (:c, :x, :doj, CAST(:et AS employment_type), "
                    " CAST(:st AS employee_status), :jr, :dept, :loc, :prob, :gs, :ns)"
                ),
                {
                    "c": company_id, "x": row["external_id"], "doj": row["date_of_joining"],
                    "et": row["employment_type"], "st": row["status"],
                    "jr": row["job_role"], "dept": row["department"],
                    "loc": row["work_location"], "prob": row["probation_status"],
                    "gs": row["gross_salary"], "ns": row["net_salary"],
                },
            )
            created += 1
        print("  · roster           %d created, %d already present (of %d)"
              % (created, EMPLOYEE_COUNT - created, EMPLOYEE_COUNT))

    # 5) Employee self-service logins (own idempotent step; needs the roster above).
    print("[seed-demo] Employee logins:")
    seed_demo_employees.seed()


if __name__ == "__main__":
    print("[seed-demo] Seeding local/demo baseline into %s"
          % settings.migrate_database_url.rsplit("/", 1)[-1])
    seed()
    print("[seed-demo] Done.")
