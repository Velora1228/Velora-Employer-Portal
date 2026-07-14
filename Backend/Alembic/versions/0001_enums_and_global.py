"""enums + global tables (companies, model_versions)

Revision ID: 0001
Revises:
Create Date: 2026-07-15
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from App.Core.enums import PG_ENUMS

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _enum(name):
    """Reference an already-created PG enum type as a column type."""
    return postgresql.ENUM(
        *[m.value for m in PG_ENUMS[name]], name=name, create_type=False
    )


def _pk():
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


def _timestamps():
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )


def upgrade() -> None:
    # NOTE: gen_random_uuid() is built into core PostgreSQL 13+, so no extension
    # is needed on the supported target. For pre-13 servers, a superuser installs
    # pgcrypto via Infra/provision_roles.sql — CREATE EXTENSION is a privileged,
    # infra-level operation and is intentionally kept out of app migrations.

    # Create every ENUM type from the single source of truth in App.Core.enums.
    for name, enum in PG_ENUMS.items():
        labels = ", ".join("'%s'" % m.value for m in enum)
        op.execute("CREATE TYPE %s AS ENUM (%s)" % (name, labels))

    op.create_table(
        "companies",
        _pk(),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("industry", sa.String(120)),
        sa.Column("size_band", sa.String(60)),
        sa.Column("payroll_cycle", sa.String(40)),
        sa.Column("employer_financial_health_flag", sa.String(40)),
        sa.Column("historical_default_rate", sa.Numeric(6, 4)),
        *_timestamps(),
    )

    op.create_table(
        "model_versions",
        _pk(),
        sa.Column("version_label", sa.String(120), nullable=False),
        sa.Column("model_kind", _enum("model_kind"), nullable=False),
        sa.Column("status", _enum("model_status"), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True)),
        sa.Column("trained_at", sa.DateTime(timezone=True)),
        sa.Column("training_data_snapshot_ref", sa.String(512)),
        sa.Column("metrics_json", postgresql.JSONB),
        sa.Column("artifact_uri", sa.String(512)),
        sa.Column("feature_lib_version", sa.String(60)),
        *_timestamps(),
    )


def downgrade() -> None:
    op.drop_table("model_versions")
    op.drop_table("companies")
    for name in reversed(list(PG_ENUMS.keys())):
        op.execute("DROP TYPE IF EXISTS %s" % name)
