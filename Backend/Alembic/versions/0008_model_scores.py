"""model_scores: champion + shadow scores per request

Revision ID: 0008
Revises: 0007
Create Date: 2026-07-19

Runs as velora_migrate (BYPASSRLS). Adds the ``model_scores`` table for shadow
scoring: every request records its champion score and any challenger (shadow)
scores for offline comparison. Tenant-scoped and RLS-isolated like its parent
recommendation; append-only in practice (grants withhold UPDATE/DELETE).
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"
TENANT = "company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"


def upgrade() -> None:
    op.create_table(
        "model_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("company_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("salary_advance_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_version_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("model_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("probability_of_repayment", sa.Numeric(5, 4)),
        sa.Column("risk_score", sa.Numeric(6, 4)),
        sa.Column("confidence", sa.Numeric(5, 4)),
        sa.Column("is_calibrated", sa.Boolean()),
        sa.Column("explanation_json", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_model_scores_company_id", "model_scores", ["company_id"])
    op.create_index("ix_model_scores_recommendation_id", "model_scores", ["recommendation_id"])

    # RLS: tenant-isolated like other tenant tables; append-only grants.
    op.execute("ALTER TABLE model_scores ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE model_scores FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON model_scores FOR ALL "
        "USING (%s OR %s) WITH CHECK (%s OR %s)" % (TENANT, SUPER, TENANT, SUPER)
    )
    op.execute("GRANT SELECT, INSERT ON model_scores TO %s" % APP_ROLE)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON model_scores")
    op.drop_index("ix_model_scores_recommendation_id", table_name="model_scores")
    op.drop_index("ix_model_scores_company_id", table_name="model_scores")
    op.drop_table("model_scores")
