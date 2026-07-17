"""auth support: token tables, user auth columns, case-insensitive email, RLS

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-18

Runs as velora_migrate (BYPASSRLS). Adds the M2 auth persistence:
* users: lockout + token_version + mfa_enrolled_at columns; case-insensitive
  email uniqueness (functional unique index on lower(email)).
* refresh_tokens / password_reset_tokens / mfa_recovery_codes tables.
* RLS policies + grants mirroring migration 0003, including the narrow
  ``auth_lookup`` SELECT exceptions used to resolve tokens by hash before a
  tenant context exists.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

APP_ROLE = "velora_app"

# Reusable RLS predicates (identical to migration 0003).
TENANT = "company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
SUPER = "current_setting('app.is_super_admin', true) = 'true'"
AUTH_LOOKUP = "current_setting('app.auth_lookup', true) = 'true'"

NEW_TABLES = ["refresh_tokens", "password_reset_tokens", "mfa_recovery_codes"]


def _pk():
    return sa.Column(
        "id",
        postgresql.UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )


def _timestamps():
    return (
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )


def _user_fk():
    return sa.Column(
        "user_id", postgresql.UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False,
    )


def _company_fk():
    # Nullable: super_admin tokens belong to no tenant (mirrors users.company_id).
    return sa.Column(
        "company_id", postgresql.UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=True,
    )


def _enable_rls(table):
    op.execute("ALTER TABLE %s ENABLE ROW LEVEL SECURITY" % table)
    op.execute("ALTER TABLE %s FORCE ROW LEVEL SECURITY" % table)


def upgrade() -> None:
    # ---- users: new auth columns --------------------------------------------
    op.add_column("users", sa.Column("mfa_enrolled_at", sa.DateTime(timezone=True)))
    op.add_column("users", sa.Column("failed_login_count", sa.Integer(),
                                     nullable=False, server_default=sa.text("0")))
    op.add_column("users", sa.Column("locked_until", sa.DateTime(timezone=True)))
    op.add_column("users", sa.Column("token_version", sa.Integer(),
                                     nullable=False, server_default=sa.text("0")))

    # ---- users: case-insensitive email uniqueness ---------------------------
    # Replace the case-sensitive unique constraint with a functional unique index
    # so 'A@x.com' and 'a@x.com' cannot both exist and login can match on lower().
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS uq_users_email")
    op.execute("CREATE UNIQUE INDEX uq_users_email_lower ON users (lower(email))")

    # ---- refresh_tokens ------------------------------------------------------
    op.create_table(
        "refresh_tokens",
        _pk(),
        _user_fk(),
        _company_fk(),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("family_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("replaced_by_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("refresh_tokens.id", ondelete="SET NULL")),
        sa.Column("user_agent", sa.String(400)),
        sa.Column("ip", sa.String(45)),
        *_timestamps(),
    )
    op.create_unique_constraint("uq_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"])
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_company_id", "refresh_tokens", ["company_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])

    # ---- password_reset_tokens ----------------------------------------------
    op.create_table(
        "password_reset_tokens",
        _pk(),
        _user_fk(),
        _company_fk(),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("purpose", sa.String(32), nullable=False, server_default=sa.text("'forgot'")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        *_timestamps(),
    )
    op.create_unique_constraint("uq_password_reset_tokens_token_hash",
                                "password_reset_tokens", ["token_hash"])
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_index("ix_password_reset_tokens_company_id", "password_reset_tokens", ["company_id"])

    # ---- mfa_recovery_codes --------------------------------------------------
    op.create_table(
        "mfa_recovery_codes",
        _pk(),
        _user_fk(),
        _company_fk(),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        *_timestamps(),
    )
    op.create_index("ix_mfa_recovery_codes_user_id", "mfa_recovery_codes", ["user_id"])
    op.create_index("ix_mfa_recovery_codes_company_id", "mfa_recovery_codes", ["company_id"])

    # ---- RLS: tenant isolation on all three ---------------------------------
    for table in NEW_TABLES:
        _enable_rls(table)
        op.execute(
            "CREATE POLICY tenant_isolation ON %s FOR ALL "
            "USING (%s OR %s) WITH CHECK (%s OR %s)"
            % (table, TENANT, SUPER, TENANT, SUPER)
        )

    # ---- RLS: narrow auth-lookup SELECT exceptions --------------------------
    # Resolve a token by its (high-entropy) hash before the tenant context is
    # known — set app.auth_lookup='true' for that single lookup and nothing else.
    # mfa_recovery_codes needs none: the user (and company) are already known
    # from the verified mfa-pending token when recovery codes are read.
    for table in ("refresh_tokens", "password_reset_tokens"):
        op.execute(
            "CREATE POLICY %s_auth_lookup ON %s FOR SELECT USING (%s)"
            % (table, table, AUTH_LOOKUP)
        )

    # ---- grants for the runtime role ----------------------------------------
    for table in NEW_TABLES:
        op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON %s TO %s" % (table, APP_ROLE))


def downgrade() -> None:
    for table in ("refresh_tokens", "password_reset_tokens"):
        op.execute("DROP POLICY IF EXISTS %s_auth_lookup ON %s" % (table, table))
    for table in NEW_TABLES:
        op.execute("DROP POLICY IF EXISTS tenant_isolation ON %s" % table)

    op.drop_table("mfa_recovery_codes")
    op.drop_table("password_reset_tokens")
    op.drop_table("refresh_tokens")

    op.execute("DROP INDEX IF EXISTS uq_users_email_lower")
    op.create_unique_constraint("uq_users_email", "users", ["email"])
    op.drop_column("users", "token_version")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_count")
    op.drop_column("users", "mfa_enrolled_at")
