"""training datasets + members: immutable, content-hashed manifests (M6 Phase 4)

Revision ID: 0012
Revises: 0011
Create Date: 2026-07-19

Runs as velora_migrate (BYPASSRLS). Adds the global training-dataset manifest and
its frozen members. Like ``model_versions``/``label_definitions`` these are global
modelling artifacts (not tenant-scoped): a global model trains across tenants, so
the dataset spans them too. Writes are super_admin operations (RLS write-guard +
permission); reads are open. No new enum (members reuse ``label_outcome``).
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"


def upgrade() -> None:
    op.create_table(
        "training_datasets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_label", sa.String(120), nullable=False),
        sa.Column("feature_lib_version", sa.String(60)),
        sa.Column("label_definition_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("label_definitions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("label_definition_version", sa.Integer(), nullable=False),
        sa.Column("filter_spec_json", postgresql.JSONB()),
        sa.Column("split_strategy", sa.String(40), nullable=False,
                  server_default="out_of_time"),
        sa.Column("split_at", sa.Date()),
        sa.Column("n_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("n_train", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("n_validation", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("n_good", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("n_bad", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("class_balance", sa.Numeric(6, 4)),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("status", sa.String(20), nullable=False, server_default="sealed"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.UniqueConstraint("dataset_label", name="uq_training_datasets_dataset_label"),
    )
    op.create_table(
        "training_dataset_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("training_datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("split", sa.String(20), nullable=False),
        sa.Column("label_outcome", postgresql.ENUM(name="label_outcome", create_type=False),
                  nullable=False),
        sa.Column("label_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("outcome_labels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature_snapshot_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("recommendation_features.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_training_dataset_members_dataset_id",
                    "training_dataset_members", ["dataset_id"])

    # Global modelling tables: super-only writes, open reads (model_versions shape).
    for table in ("training_datasets", "training_dataset_members"):
        op.execute("GRANT SELECT, INSERT, UPDATE ON %s TO %s" % (table, APP_ROLE))
        op.execute("ALTER TABLE %s ENABLE ROW LEVEL SECURITY" % table)
        op.execute("ALTER TABLE %s FORCE ROW LEVEL SECURITY" % table)
        op.execute("CREATE POLICY %s_read ON %s FOR SELECT USING (true)" % (table, table))
        op.execute("CREATE POLICY %s_write ON %s FOR ALL USING (%s) WITH CHECK (%s)"
                   % (table, table, SUPER, SUPER))


def downgrade() -> None:
    for table in ("training_dataset_members", "training_datasets"):
        op.execute("DROP POLICY IF EXISTS %s_write ON %s" % (table, table))
        op.execute("DROP POLICY IF EXISTS %s_read ON %s" % (table, table))
    op.drop_index("ix_training_dataset_members_dataset_id",
                  table_name="training_dataset_members")
    op.drop_table("training_dataset_members")
    op.drop_table("training_datasets")
