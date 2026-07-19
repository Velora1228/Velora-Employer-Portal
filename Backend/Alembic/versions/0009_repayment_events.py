"""repayment_events: append-only cash ledger (M6 Phase 1)

Revision ID: 0009
Revises: 0008
Create Date: 2026-07-19

Runs as velora_migrate (BYPASSRLS). Adds the ``repayment_events`` ledger — the
source of truth for money movement on a disbursed advance. The schedule
(``repayment_records``) and obligation balance are derived projections of this
ledger, recomputed by ``settlement_service``.

Tenant-scoped and RLS-isolated like its parent recommendation; append-only,
enforced both by the ``velora_block_mutation`` trigger (created in 0003) and by
withholding UPDATE/DELETE at the grant level (defense in depth — the same
treatment as ``audit_logs``/``access_audit``).

The ``repayment_event_type`` enum is part of ``App.Core.enums.PG_ENUMS``, so a
from-scratch install already creates it in migration 0001; the guarded DO block
below creates it on databases that were provisioned before it existed.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"
TENANT = "company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"


def upgrade() -> None:
    # Idempotent enum creation: no-op on a fresh install (0001 already made it).
    op.execute(
        "DO $$ BEGIN "
        "CREATE TYPE repayment_event_type AS ENUM "
        "('payment_posted', 'payment_reversed', 'waiver', 'write_off'); "
        "EXCEPTION WHEN duplicate_object THEN null; END $$"
    )

    op.create_table(
        "repayment_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("company_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("repayment_record_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("repayment_records.id", ondelete="SET NULL")),
        sa.Column("event_type",
                  postgresql.ENUM(name="repayment_event_type", create_type=False),
                  nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("reverses_event_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("repayment_events.id", ondelete="SET NULL")),
        sa.Column("source", postgresql.ENUM(name="data_source", create_type=False)),
        sa.Column("note", sa.Text()),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_repayment_events_company_id", "repayment_events", ["company_id"])
    op.create_index("ix_repayment_events_recommendation_id", "repayment_events",
                    ["recommendation_id"])

    # RLS: tenant-isolated like other tenant tables.
    op.execute("ALTER TABLE repayment_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE repayment_events FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON repayment_events FOR ALL "
        "USING (%s OR %s) WITH CHECK (%s OR %s)" % (TENANT, SUPER, TENANT, SUPER)
    )
    # Append-only: no UPDATE/DELETE grant, plus the shared trigger (from 0003).
    op.execute("GRANT SELECT, INSERT ON repayment_events TO %s" % APP_ROLE)
    op.execute(
        "CREATE TRIGGER repayment_events_append_only "
        "BEFORE UPDATE OR DELETE ON repayment_events "
        "FOR EACH ROW EXECUTE FUNCTION velora_block_mutation()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS repayment_events_append_only ON repayment_events")
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON repayment_events")
    op.drop_index("ix_repayment_events_recommendation_id", table_name="repayment_events")
    op.drop_index("ix_repayment_events_company_id", table_name="repayment_events")
    op.drop_table("repayment_events")
    # The repayment_event_type enum is owned by PG_ENUMS/0001 (dropped at base);
    # leave it here so a single-step downgrade doesn't strand dependents.
