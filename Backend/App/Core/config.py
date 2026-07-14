"""Application configuration.

Two database URLs on purpose:
- ``database_url``  -> the RLS-enforced runtime role (``velora_app``). All request
  traffic uses this. It is NOT allowed to bypass row-level security.
- ``migrate_database_url`` -> the schema-owning ``velora_migrate`` role
  (``BYPASSRLS``). Used only by Alembic to run DDL and by the seed migration.

Keeping them distinct is what makes the RLS guarantee real: normal app code
physically cannot connect with a bypass-capable role.
"""
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VELORA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Runtime connection — RLS enforced (velora_app).
    database_url: str = Field(
        default="postgresql+psycopg2://velora_app:velora_app@localhost:5432/velora",
    )
    # Migration/seed connection — BYPASSRLS (velora_migrate).
    migrate_database_url: str = Field(
        default="postgresql+psycopg2://velora_migrate:velora_migrate@localhost:5432/velora",
    )

    # Bootstrap super_admin, seeded by migration 0004 with must_reset_password=True.
    bootstrap_admin_email: str = Field(default="admin@velora.local")
    # If unset, the seed migration generates a random one and prints it once.
    bootstrap_admin_password: Optional[str] = Field(default=None)

    sql_echo: bool = Field(default=False)


settings = Settings()
