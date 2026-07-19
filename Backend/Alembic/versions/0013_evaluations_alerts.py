"""model evaluations + outcome alerts (M6 Phase 5)

Revision ID: 0013
Revises: 0012
Create Date: 2026-07-19

Runs as velora_migrate (BYPASSRLS).

* ``model_evaluations`` — global, immutable out-of-time evaluation reports that
  gate promotion of loop-trained models. Read-open, super-only + append-only
  writes (grant withholds UPDATE/DELETE).
* ``outcome_alerts`` — tenant-scoped, RLS-isolated, append-only monitoring
  findings (grant + ``velora_block_mutation`` trigger).

No new enum.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"
TENANT = "company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"


def upgrade() -> None:
    # ---- model_evaluations (global, append-only) ----------------------------
    op.create_table(
        "model_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("training_datasets.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("baseline_model_version_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("model_versions.id", ondelete="SET NULL")),
        sa.Column("split", sa.String(20), nullable=False, server_default="validation"),
        sa.Column("metrics_json", postgresql.JSONB()),
        sa.Column("comparison_json", postgresql.JSONB()),
        sa.Column("verdict", sa.String(30), nullable=False),
        sa.Column("passed_gate", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_by", postgresql.UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_model_evaluations_model_version_id", "model_evaluations",
                    ["model_version_id"])
    op.execute("GRANT SELECT, INSERT ON model_evaluations TO %s" % APP_ROLE)
    op.execute("ALTER TABLE model_evaluations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE model_evaluations FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY model_evaluations_read ON model_evaluations "
               "FOR SELECT USING (true)")
    op.execute("CREATE POLICY model_evaluations_write ON model_evaluations FOR ALL "
               "USING (%s) WITH CHECK (%s)" % (SUPER, SUPER))

    # ---- outcome_alerts (tenant, append-only) -------------------------------
    op.create_table(
        "outcome_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("company_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("alert_type", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("metric", sa.Text()),
        sa.Column("value", sa.Numeric(12, 4)),
        sa.Column("threshold", sa.Numeric(12, 4)),
        sa.Column("detail_json", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_outcome_alerts_company_id", "outcome_alerts", ["company_id"])
    op.execute("ALTER TABLE outcome_alerts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE outcome_alerts FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON outcome_alerts FOR ALL "
        "USING (%s OR %s) WITH CHECK (%s OR %s)" % (TENANT, SUPER, TENANT, SUPER)
    )
    op.execute("GRANT SELECT, INSERT ON outcome_alerts TO %s" % APP_ROLE)
    op.execute(
        "CREATE TRIGGER outcome_alerts_append_only "
        "BEFORE UPDATE OR DELETE ON outcome_alerts "
        "FOR EACH ROW EXECUTE FUNCTION velora_block_mutation()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS outcome_alerts_append_only ON outcome_alerts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON outcome_alerts")
    op.drop_index("ix_outcome_alerts_company_id", table_name="outcome_alerts")
    op.drop_table("outcome_alerts")

    op.execute("DROP POLICY IF EXISTS model_evaluations_write ON model_evaluations")
    op.execute("DROP POLICY IF EXISTS model_evaluations_read ON model_evaluations")
    op.drop_index("ix_model_evaluations_model_version_id", table_name="model_evaluations")
    op.drop_table("model_evaluations")
