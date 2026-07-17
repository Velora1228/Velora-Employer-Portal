"""employee domain: lifecycle status, business-key uniqueness, filter indexes

Revision ID: 0006
Revises: 0005
Create Date: 2026-07-18

Runs as velora_migrate (BYPASSRLS). M3 employee-management foundation:
* ``employee_status`` PG enum + ``employees.status`` column (default 'active').
* ``UNIQUE (company_id, employee_external_id)`` — the business key that makes CSV
  upsert idempotent.
* Composite indexes to keep tenant-scoped filtering/pagination fast.

The enum is created idempotently: on a from-scratch install migration 0001
already creates it (it is in ``PG_ENUMS``); on an existing database 0006 creates
it here. Either way it exists exactly once.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Idempotent enum create (see module docstring for why).
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'employee_status') THEN "
        "CREATE TYPE employee_status AS ENUM ('active', 'inactive', 'archived'); "
        "END IF; END $$;"
    )

    op.add_column(
        "employees",
        sa.Column(
            "status",
            postgresql.ENUM("active", "inactive", "archived",
                            name="employee_status", create_type=False),
            nullable=False,
            server_default=sa.text("'active'"),
        ),
    )

    # Business key / upsert target. Existing data must already be unique on this
    # pair; if not, this will (correctly) fail and surface the duplicate.
    op.create_unique_constraint(
        "uq_employees_company_external_id", "employees",
        ["company_id", "employee_external_id"],
    )

    # Tenant-scoped filter/sort support.
    op.create_index("ix_employees_company_status", "employees", ["company_id", "status"])
    op.create_index("ix_employees_company_department", "employees", ["company_id", "department"])
    # Keyset pagination sorts on (created_at, id) within a tenant.
    op.create_index("ix_employees_company_created_at_id", "employees",
                    ["company_id", "created_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_employees_company_created_at_id", table_name="employees")
    op.drop_index("ix_employees_company_department", table_name="employees")
    op.drop_index("ix_employees_company_status", table_name="employees")
    op.drop_constraint("uq_employees_company_external_id", "employees", type_="unique")
    op.drop_column("employees", "status")
    op.execute("DROP TYPE IF EXISTS employee_status")
