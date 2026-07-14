"""row-level security policies, grants, and append-only triggers

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-15

Assumes roles velora_app and velora_migrate already exist (see
Infra/provision_roles.sql). Run as velora_migrate (BYPASSRLS).
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"

# --- reusable RLS predicates -------------------------------------------------
TENANT = "company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"
AUTH_LOOKUP = "current_setting('app.auth_lookup', true) = 'true'"
MONITOR_CTX = "current_setting('app.access_context', true) IN ('bias_audit', 'compliance')"

# Standard tenant tables: simple company match, both read and write.
STD_TENANT = [
    "employees",
    "employment_history_events",
    "policy_rules",
    "salary_advance_requests",
    "recommendations",
    "recommendation_features",
    "repayment_records",
    "financial_obligations",
    "consent_records",
]
# Append-only tables: tenant-scoped reads/inserts; UPDATE/DELETE blocked by
# trigger AND withheld at the grant level (defense in depth).
APPEND_ONLY = ["audit_logs", "access_audit"]


def _enable(table):
    op.execute("ALTER TABLE %s ENABLE ROW LEVEL SECURITY" % table)
    op.execute("ALTER TABLE %s FORCE ROW LEVEL SECURITY" % table)


def upgrade() -> None:
    # ---- companies (global table, but tenant-restricted visibility) ----------
    _enable("companies")
    op.execute(
        "CREATE POLICY companies_rw ON companies FOR ALL "
        "USING (id = NULLIF(current_setting('app.current_company_id', true), '')::uuid OR %s) "
        "WITH CHECK (id = NULLIF(current_setting('app.current_company_id', true), '')::uuid OR %s)"
        % (SUPER, SUPER)
    )

    # ---- standard tenant + append-only tables --------------------------------
    for table in STD_TENANT + APPEND_ONLY:
        _enable(table)
        op.execute(
            "CREATE POLICY tenant_isolation ON %s FOR ALL "
            "USING (%s OR %s) WITH CHECK (%s OR %s)"
            % (table, TENANT, SUPER, TENANT, SUPER)
        )

    # ---- users: tenant read/write + a narrow auth-lookup SELECT exception ----
    _enable("users")
    op.execute(
        "CREATE POLICY users_rw ON users FOR ALL "
        "USING (%s OR %s) WITH CHECK (%s OR %s)" % (TENANT, SUPER, TENANT, SUPER)
    )
    # M2 login resolves email -> tenant before the tenant context is known; this
    # SELECT-only exception is enabled by setting app.auth_lookup='true' for that
    # single lookup and nothing else.
    op.execute(
        "CREATE POLICY users_auth_lookup ON users FOR SELECT USING (%s)" % AUTH_LOOKUP
    )

    # ---- employee_monitor_attributes: protected data, read-locked ------------
    _enable("employee_monitor_attributes")
    # Readable ONLY under bias_audit/compliance context or by super_admin. The
    # recommendation/ML paths (no access_context) are structurally denied.
    op.execute(
        "CREATE POLICY monitor_read ON employee_monitor_attributes FOR SELECT "
        "USING (%s OR (%s AND %s))" % (SUPER, TENANT, MONITOR_CTX)
    )
    op.execute(
        "CREATE POLICY monitor_insert ON employee_monitor_attributes FOR INSERT "
        "WITH CHECK (%s OR %s)" % (TENANT, SUPER)
    )
    op.execute(
        "CREATE POLICY monitor_update ON employee_monitor_attributes FOR UPDATE "
        "USING (%s OR (%s AND %s)) WITH CHECK (%s OR %s)"
        % (SUPER, TENANT, MONITOR_CTX, TENANT, SUPER)
    )
    op.execute(
        "CREATE POLICY monitor_delete ON employee_monitor_attributes FOR DELETE "
        "USING (%s OR (%s AND %s))" % (SUPER, TENANT, MONITOR_CTX)
    )

    # ---- append-only enforcement (trigger) -----------------------------------
    # No format specifiers in the message: a literal '%' in op.execute() collides
    # with the DBAPI's parameter handling. The blocked table/op is evident from
    # the failing statement's own context, so a static message is sufficient.
    op.execute(
        "CREATE OR REPLACE FUNCTION velora_block_mutation() RETURNS trigger AS $$ "
        "BEGIN "
        "RAISE EXCEPTION 'This table is append-only; UPDATE and DELETE are not permitted'; "
        "END; $$ LANGUAGE plpgsql"
    )
    for table in APPEND_ONLY:
        op.execute(
            "CREATE TRIGGER %s_append_only BEFORE UPDATE OR DELETE ON %s "
            "FOR EACH ROW EXECUTE FUNCTION velora_block_mutation()" % (table, table)
        )

    # ---- privileges for the runtime role -------------------------------------
    op.execute("GRANT USAGE ON SCHEMA public TO %s" % APP_ROLE)
    # Full DML on read/write tenant tables + companies.
    for table in STD_TENANT + ["users", "employee_monitor_attributes", "companies"]:
        op.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON %s TO %s" % (table, APP_ROLE)
        )
    # Append-only tables: no UPDATE/DELETE grant at all.
    for table in APPEND_ONLY:
        op.execute("GRANT SELECT, INSERT ON %s TO %s" % (table, APP_ROLE))
    # Shared model registry: read-only from the app in M1.
    op.execute("GRANT SELECT ON model_versions TO %s" % APP_ROLE)


def downgrade() -> None:
    for table in APPEND_ONLY:
        op.execute("DROP TRIGGER IF EXISTS %s_append_only ON %s" % (table, table))
    op.execute("DROP FUNCTION IF EXISTS velora_block_mutation()")

    op.execute("DROP POLICY IF EXISTS monitor_delete ON employee_monitor_attributes")
    op.execute("DROP POLICY IF EXISTS monitor_update ON employee_monitor_attributes")
    op.execute("DROP POLICY IF EXISTS monitor_insert ON employee_monitor_attributes")
    op.execute("DROP POLICY IF EXISTS monitor_read ON employee_monitor_attributes")
    op.execute("DROP POLICY IF EXISTS users_auth_lookup ON users")
    op.execute("DROP POLICY IF EXISTS users_rw ON users")
    for table in STD_TENANT + APPEND_ONLY:
        op.execute("DROP POLICY IF EXISTS tenant_isolation ON %s" % table)
    op.execute("DROP POLICY IF EXISTS companies_rw ON companies")

    for table in STD_TENANT + APPEND_ONLY + [
        "users",
        "employee_monitor_attributes",
        "companies",
    ]:
        op.execute("ALTER TABLE %s NO FORCE ROW LEVEL SECURITY" % table)
        op.execute("ALTER TABLE %s DISABLE ROW LEVEL SECURITY" % table)
