"""Alembic environment.

Connects with the BYPASSRLS ``velora_migrate`` role (via
``settings.migrate_database_url``) so DDL and the seed migration are not blocked
by row-level security. Runtime traffic never uses this role.
"""
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from App.Core.config import settings
from App.Db.base import Base

# Import models so Base.metadata is fully populated (used for autogenerate diffs).
import App.Db.models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.migrate_database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.migrate_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    cfg = config.get_section(config.config_ini_section) or {}
    cfg["sqlalchemy.url"] = settings.migrate_database_url
    connectable = engine_from_config(cfg, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
