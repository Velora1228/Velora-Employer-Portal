"""label definitions + immutable outcome labels (M6 Phase 3)

Revision ID: 0011
Revises: 0010
Create Date: 2026-07-19

Runs as velora_migrate (BYPASSRLS).

* ``label_definitions`` — global, versioned config-not-code definition of good/bad
  outcomes. One active row (partial unique index). Follows the ``model_versions``
  security shape: RLS read-open, writes gated to super_admin, app role granted
  INSERT/UPDATE. Version 1 is seeded from ``App.Core.label_defaults``.
* ``outcome_labels`` — tenant-scoped, RLS-isolated, append-only immutable label
  snapshots (grant + ``velora_block_mutation`` trigger).

The ``label_outcome`` enum is in ``PG_ENUMS`` (created by 0001 on fresh installs);
the guarded DO block covers pre-existing databases.
"""
import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from App.Core.label_defaults import DEFAULT_LABEL_DEFINITION

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"
TENANT = "company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"
_ACTIVE_INDEX = "uq_label_definitions_one_active"


def upgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "CREATE TYPE label_outcome AS ENUM "
        "('good', 'bad', 'indeterminate', 'censored'); "
        "EXCEPTION WHEN duplicate_object THEN null; END $$"
    )

    # ---- label_definitions (global) -----------------------------------------
    op.create_table(
        "label_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("config_json", postgresql.JSONB(), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("created_by", postgresql.UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.UniqueConstraint("version", name="uq_label_definitions_version"),
    )
    # One active definition, guaranteed in the database.
    op.execute(
        "CREATE UNIQUE INDEX %s ON label_definitions ((is_active)) WHERE is_active"
        % _ACTIVE_INDEX
    )
    # model_versions security shape: read-open, super-only writes.
    op.execute("GRANT SELECT, INSERT, UPDATE ON label_definitions TO %s" % APP_ROLE)
    op.execute("ALTER TABLE label_definitions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE label_definitions FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY label_definitions_read ON label_definitions "
               "FOR SELECT USING (true)")
    op.execute("CREATE POLICY label_definitions_write ON label_definitions FOR ALL "
               "USING (%s) WITH CHECK (%s)" % (SUPER, SUPER))
    # Seed version 1 (BYPASSRLS migrate role).
    op.execute(
        sa.text(
            "INSERT INTO label_definitions (version, is_active, config_json, notes) "
            "VALUES (1, true, CAST(:cfg AS jsonb), :notes)"
        ).bindparams(cfg=json.dumps(DEFAULT_LABEL_DEFINITION),
                     notes="seeded default (M6)")
    )

    # ---- outcome_labels (tenant, append-only) -------------------------------
    op.create_table(
        "outcome_labels",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("company_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label_definition_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("label_definitions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("label_definition_version", sa.Integer(), nullable=False),
        sa.Column("outcome", postgresql.ENUM(name="label_outcome", create_type=False),
                  nullable=False),
        sa.Column("is_mature", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("matured_at", sa.Date()),
        sa.Column("observed_dpd", sa.Integer()),
        sa.Column("recovery_ratio", sa.Numeric(6, 4)),
        sa.Column("reason", sa.Text()),
        sa.Column("provenance_json", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_outcome_labels_company_id", "outcome_labels", ["company_id"])
    op.create_index("ix_outcome_labels_recommendation_id", "outcome_labels",
                    ["recommendation_id"])
    op.execute("ALTER TABLE outcome_labels ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE outcome_labels FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenant_isolation ON outcome_labels FOR ALL "
        "USING (%s OR %s) WITH CHECK (%s OR %s)" % (TENANT, SUPER, TENANT, SUPER)
    )
    op.execute("GRANT SELECT, INSERT ON outcome_labels TO %s" % APP_ROLE)
    op.execute(
        "CREATE TRIGGER outcome_labels_append_only "
        "BEFORE UPDATE OR DELETE ON outcome_labels "
        "FOR EACH ROW EXECUTE FUNCTION velora_block_mutation()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS outcome_labels_append_only ON outcome_labels")
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON outcome_labels")
    op.drop_index("ix_outcome_labels_recommendation_id", table_name="outcome_labels")
    op.drop_index("ix_outcome_labels_company_id", table_name="outcome_labels")
    op.drop_table("outcome_labels")

    op.execute("DROP POLICY IF EXISTS label_definitions_write ON label_definitions")
    op.execute("DROP POLICY IF EXISTS label_definitions_read ON label_definitions")
    op.execute("DROP INDEX IF EXISTS %s" % _ACTIVE_INDEX)
    op.drop_table("label_definitions")
    # label_outcome enum owned by PG_ENUMS/0001 (dropped at base).
