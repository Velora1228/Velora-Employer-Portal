"""Seed employee self-service login accounts for the demo tenant.

Why this is a script, not a migration: the demo company (Northwind Traders) and
its 32 employee *records* are populated out of band into the dev database, not by
a committed migration — so a migration here would be a no-op in that environment
and couldn't link to rows that don't exist yet. This script instead links real
login identities to employees that already exist, which is exactly what the
employee-portal work needs to be exercised.

It is DEV/DEMO ONLY and idempotent: re-running it never duplicates or mutates an
existing account. It creates ``role = employee`` users, each linked to an
existing employee record via ``users.employee_id``, so the M2 auth path and the
self-service request flow (which resolves the caller's own ``employee_id``) work
end to end.

Runs as the ``velora_migrate`` role (BYPASSRLS), like the Alembic seed, so RLS
does not block the lookups or inserts.

Usage (from ``Backend/`` with the venv active)::

    python -m App.Scripts.seed_demo_employees

Prints every account and its credentials so an operator can sign in immediately.
"""
from typing import List, Tuple

import sqlalchemy as sa
from sqlalchemy import create_engine

from App.Core.config import settings
from App.Core.security import hash_password

# The demo tenant whose employees receive login accounts.
COMPANY_NAME = "Northwind Traders"

# Shared demo password (matches the CLAUDE.md convention for dev accounts).
DEMO_PASSWORD = "Test1234!"

# (employee_external_id, login email). Kept intentionally small — a handful of
# real, active employees is enough to exercise the portal; extend as needed.
DEMO_EMPLOYEES: List[Tuple[str, str]] = [
    ("NW-0001", "employee@northwind.dev"),
    ("NW-0002", "nw-0002@northwind.dev"),
    ("NW-0003", "nw-0003@northwind.dev"),
]


def seed() -> int:
    """Create any missing demo employee accounts. Returns the number created."""
    engine = create_engine(settings.migrate_database_url, future=True)
    created = 0
    password_hash = hash_password(DEMO_PASSWORD)

    with engine.begin() as conn:
        company_id = conn.execute(
            sa.text("SELECT id FROM companies WHERE name = :n"), {"n": COMPANY_NAME}
        ).scalar_one_or_none()
        if company_id is None:
            print(
                "[seed-employees] Company %r not found — nothing to seed. "
                "Populate the demo tenant first." % COMPANY_NAME
            )
            return 0

        print("[seed-employees] Company %r -> %s" % (COMPANY_NAME, company_id))
        for external_id, email in DEMO_EMPLOYEES:
            employee_id = conn.execute(
                sa.text(
                    "SELECT id FROM employees "
                    "WHERE company_id = :c AND employee_external_id = :x"
                ),
                {"c": company_id, "x": external_id},
            ).scalar_one_or_none()
            if employee_id is None:
                print("  · %-8s SKIP (no employee record for this id)" % external_id)
                continue

            existing = conn.execute(
                sa.text("SELECT role, employee_id FROM users WHERE email = :e"),
                {"e": email},
            ).first()
            if existing is not None:
                print(
                    "  · %-8s exists (%s, %s) — left unchanged"
                    % (external_id, email, existing.role)
                )
                continue

            conn.execute(
                sa.text(
                    "INSERT INTO users "
                    "(email, password_hash, role, company_id, employee_id, "
                    " is_active, must_reset_password, mfa_enabled) "
                    "VALUES (:e, :h, 'employee', :c, :emp, true, false, false)"
                ),
                {"e": email, "h": password_hash, "c": company_id, "emp": employee_id},
            )
            created += 1
            print("  · %-8s CREATED %s / %s" % (external_id, email, DEMO_PASSWORD))

    print(
        "[seed-employees] Done. %d account(s) created; %d already present."
        % (created, len(DEMO_EMPLOYEES) - created)
    )
    return created


if __name__ == "__main__":
    seed()
