"""delinquency tracking: advance_delinquency + delinquency_transitions (M6 Phase 2)

Revision ID: 0010
Revises: 0009
Create Date: 2026-07-19

Runs as velora_migrate (BYPASSRLS). Adds the delinquency projection and its
append-only transition history:

* ``advance_delinquency`` — one upserted row per disbursed advance (current DPD
  bucket + sticky worst-ever/default facts). Tenant-scoped, RLS-isolated; the app
  role gets SELECT/INSERT/UPDATE because the row is re-derived in place on each
  recompute.
* ``delinquency_transitions`` — append-only state-change log (roll-rate
  substrate), enforced by grant + the shared ``velora_block_mutation`` trigger.

The ``delinquency_state`` enum is in ``PG_ENUMS`` (created by 0001 on a fresh
install); the guarded DO block creates it on pre-existing databases.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"
TENANT = "company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"


def _enum_col(nullable=True):
    return postgresql.ENUM(name="delinquency_state", create_type=False)


def upgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "CREATE TYPE delinquency_state AS ENUM "
        "('current', 'dpd_1_29', 'dpd_30_59', 'dpd_60_89', 'dpd_90_plus', "
        " 'settled', 'written_off'); "
        "EXCEPTION WHEN duplicate_object THEN null; END $$"
    )

    op.create_table(
        "advance_delinquency",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("company_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("days_past_due", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("worst_dpd", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("delinquency_state", _enum_col(), nullable=False),
        sa.Column("outstanding_amount", sa.Numeric(14, 2)),
        sa.Column("oldest_unpaid_due_date", sa.Date()),
        sa.Column("missed_installments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("first_payment_default", sa.Boolean(), nullable=False,
                  server_default=sa.text("false")),
        sa.Column("ever_defaulted", sa.Boolean(), nullable=False,
                  server_default=sa.text("false")),
        sa.Column("entered_default_at", sa.Date()),
        sa.Column("settled_at", sa.Date()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.UniqueConstraint("recommendation_id",
                            name="uq_advance_delinquency_recommendation_id"),
    )
    op.create_index("ix_advance_delinquency_company_id", "advance_delinquency",
                    ["company_id"])

    op.create_table(
        "delinquency_transitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("company_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("from_state", _enum_col()),
        sa.Column("to_state", _enum_col(), nullable=False),
        sa.Column("days_past_due", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_delinquency_transitions_company_id", "delinquency_transitions",
                    ["company_id"])
    op.create_index("ix_delinquency_transitions_recommendation_id",
                    "delinquency_transitions", ["recommendation_id"])

    # RLS on both.
    for table in ("advance_delinquency", "delinquency_transitions"):
        op.execute("ALTER TABLE %s ENABLE ROW LEVEL SECURITY" % table)
        op.execute("ALTER TABLE %s FORCE ROW LEVEL SECURITY" % table)
        op.execute(
            "CREATE POLICY tenant_isolation ON %s FOR ALL "
            "USING (%s OR %s) WITH CHECK (%s OR %s)"
            % (table, TENANT, SUPER, TENANT, SUPER)
        )

    # Projection: re-derived in place -> needs UPDATE.
    op.execute("GRANT SELECT, INSERT, UPDATE ON advance_delinquency TO %s" % APP_ROLE)
    # Transitions: append-only (grant + trigger).
    op.execute("GRANT SELECT, INSERT ON delinquency_transitions TO %s" % APP_ROLE)
    op.execute(
        "CREATE TRIGGER delinquency_transitions_append_only "
        "BEFORE UPDATE OR DELETE ON delinquency_transitions "
        "FOR EACH ROW EXECUTE FUNCTION velora_block_mutation()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS delinquency_transitions_append_only "
               "ON delinquency_transitions")
    for table in ("delinquency_transitions", "advance_delinquency"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation ON %s" % table)
    op.drop_index("ix_delinquency_transitions_recommendation_id",
                  table_name="delinquency_transitions")
    op.drop_index("ix_delinquency_transitions_company_id",
                  table_name="delinquency_transitions")
    op.drop_table("delinquency_transitions")
    op.drop_index("ix_advance_delinquency_company_id", table_name="advance_delinquency")
    op.drop_table("advance_delinquency")
    # delinquency_state enum owned by PG_ENUMS/0001 (dropped at base).
