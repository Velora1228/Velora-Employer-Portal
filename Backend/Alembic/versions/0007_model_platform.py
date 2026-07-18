"""model platform: single-active-model guarantee + model_change audit label

Revision ID: 0007
Revises: 0006
Create Date: 2026-07-19

Runs as velora_migrate (BYPASSRLS). M5 model-platform foundation:
* Partial unique index enforcing **one active model per scope** (global, keyed by
  a sentinel, or a single company) — makes the registry's "one active" a database
  guarantee, not a convention.
* Adds the ``model_change`` label to the ``audit_action`` enum for model-registry
  lifecycle auditing. Added idempotently: on a from-scratch install migration 0001
  already includes it (it is derived from ``PG_ENUMS``); on an existing database it
  is added here. ``ADD VALUE`` is not used within this migration, so it is safe in
  PostgreSQL's per-migration transaction.
* Lets the app role write ``model_versions`` (registry management), but guards
  writes with RLS so only a super_admin session may INSERT/UPDATE — reads stay
  open to every tenant (scoring must resolve the active model). Model management
  is a platform operation; this is defense-in-depth behind the MODEL_MANAGE gate.

No new tables here — the ``model_scores`` table for shadow scoring arrives with
that phase.
"""
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

_SENTINEL = "00000000-0000-0000-0000-000000000000"
_ACTIVE_INDEX = "uq_model_versions_one_active_per_scope"
_SUPER = "current_setting('app.is_super_admin', true) = 'true'"


def upgrade() -> None:
    op.execute(
        "ALTER TYPE audit_action ADD VALUE IF NOT EXISTS 'model_change'"
    )
    # One active model per scope: company_id when set, else a sentinel for the
    # global (NULL) bucket so the NULLs collapse to a single active slot.
    op.execute(
        "CREATE UNIQUE INDEX %s ON model_versions "
        "((COALESCE(company_id, '%s'::uuid))) WHERE status = 'active'"
        % (_ACTIVE_INDEX, _SENTINEL)
    )
    # Registry management runs as the app role; grant writes but gate them with RLS.
    op.execute("GRANT INSERT, UPDATE ON model_versions TO velora_app")
    op.execute("ALTER TABLE model_versions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE model_versions FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY model_versions_read ON model_versions FOR SELECT USING (true)")
    op.execute(
        "CREATE POLICY model_versions_write ON model_versions FOR ALL "
        "USING (%s) WITH CHECK (%s)" % (_SUPER, _SUPER)
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS model_versions_write ON model_versions")
    op.execute("DROP POLICY IF EXISTS model_versions_read ON model_versions")
    op.execute("ALTER TABLE model_versions NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE model_versions DISABLE ROW LEVEL SECURITY")
    op.execute("REVOKE INSERT, UPDATE ON model_versions FROM velora_app")
    op.execute("DROP INDEX IF EXISTS %s" % _ACTIVE_INDEX)
    # PostgreSQL cannot drop an enum value; the 'model_change' label is left in
    # place (a full downgrade to base drops the audit_action type entirely).
