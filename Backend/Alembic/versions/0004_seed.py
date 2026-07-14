"""seed: heuristic model v0 + bootstrap super_admin

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-15

Runs as velora_migrate (BYPASSRLS), so RLS does not block these inserts.
Idempotent: safe to re-run. Only global (tenant-independent) rows are seeded;
the default policy template is applied per-company at onboarding (M3), not here.
"""
import secrets

import sqlalchemy as sa
from alembic import op

from App.Core.config import settings
from App.Core.security import hash_password

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

HEURISTIC_LABEL = "heuristic-v0"


def upgrade() -> None:
    bind = op.get_bind()

    # 1) Heuristic model v0 — so every recommendation references a real
    #    model_version before any trained model exists (M1 decision #4).
    exists = bind.execute(
        sa.text("SELECT 1 FROM model_versions WHERE version_label = :l"),
        {"l": HEURISTIC_LABEL},
    ).first()
    if not exists:
        bind.execute(
            sa.text(
                "INSERT INTO model_versions "
                "(version_label, model_kind, status, feature_lib_version) "
                "VALUES (:l, 'heuristic', 'active', '0.0.0')"
            ),
            {"l": HEURISTIC_LABEL},
        )

    # 2) Bootstrap super_admin (company_id NULL), forced first-login reset.
    admin_exists = bind.execute(
        sa.text("SELECT 1 FROM users WHERE email = :e"),
        {"e": settings.bootstrap_admin_email},
    ).first()
    if not admin_exists:
        password = settings.bootstrap_admin_password
        if not password:
            password = secrets.token_urlsafe(16)
            # Printed once so the operator can log in and immediately reset it.
            print(
                "\n[velora seed] Generated bootstrap super_admin password for "
                "%s: %s\n[velora seed] You will be forced to reset it on first "
                "login.\n" % (settings.bootstrap_admin_email, password)
            )
        bind.execute(
            sa.text(
                "INSERT INTO users "
                "(email, password_hash, role, is_active, must_reset_password) "
                "VALUES (:e, :h, 'super_admin', true, true)"
            ),
            {"e": settings.bootstrap_admin_email, "h": hash_password(password)},
        )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text("DELETE FROM users WHERE email = :e AND role = 'super_admin'"),
        {"e": settings.bootstrap_admin_email},
    )
    bind.execute(
        sa.text("DELETE FROM model_versions WHERE version_label = :l"),
        {"l": HEURISTIC_LABEL},
    )
