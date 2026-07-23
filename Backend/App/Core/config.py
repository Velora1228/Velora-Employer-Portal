"""Application configuration.

Two database URLs on purpose:
- ``database_url``  -> the RLS-enforced runtime role (``velora_app``). All request
  traffic uses this. It is NOT allowed to bypass row-level security.
- ``migrate_database_url`` -> the schema-owning ``velora_migrate`` role
  (``BYPASSRLS``). Used only by Alembic to run DDL and by the seed migration.

Keeping them distinct is what makes the RLS guarantee real: normal app code
physically cannot connect with a bypass-capable role.

M2 adds the auth/API settings: JWT signing (asymmetric — FastAPI holds the
private key, other services verify with the public key only), token lifetimes,
refresh-cookie flags, MFA, and login lockout. Secrets come from the environment
(``VELORA_`` prefix) or a ``.env`` file and are kept distinct from DB creds.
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

    # ---- Database ------------------------------------------------------------
    # Runtime connection — RLS enforced (velora_app).
    database_url: str = Field(
        default="postgresql+psycopg2://velora_app:velora_app@localhost:5432/velora",
    )
    # Migration/seed connection — BYPASSRLS (velora_migrate).
    migrate_database_url: str = Field(
        default="postgresql+psycopg2://velora_migrate:velora_migrate@localhost:5432/velora",
    )
    sql_echo: bool = Field(default=False)

    # ---- Bootstrap super_admin (seeded by migration 0004) --------------------
    bootstrap_admin_email: str = Field(default="admin@velora.local")
    # If unset, the seed migration generates a random one and prints it once.
    bootstrap_admin_password: Optional[str] = Field(default=None)

    # ---- JWT signing (M2, decision A) ----------------------------------------
    # EdDSA (Ed25519) is the primary algorithm; RS256 is the documented fallback.
    # The private key is held ONLY by this service; verifiers use the public key.
    jwt_algorithm: str = Field(default="EdDSA")
    jwt_kid: str = Field(default="velora-dev-1")
    jwt_issuer: str = Field(default="velora")
    jwt_audience: str = Field(default="velora-api")
    # Key material: prefer a file path (dev/local); inline PEM env vars are
    # supported for secret-manager style deployments. Private key is optional so
    # verify-only consumers (e.g. the future ML service) can run with the public
    # key alone.
    jwt_private_key_path: Optional[str] = Field(default="Secrets/jwt_ed25519_private.pem")
    jwt_public_key_path: Optional[str] = Field(default="Secrets/jwt_ed25519_public.pem")
    jwt_private_key: Optional[str] = Field(default=None)  # inline PEM (overrides path)
    jwt_public_key: Optional[str] = Field(default=None)   # inline PEM (overrides path)

    # ---- Token lifetimes (seconds) -------------------------------------------
    access_token_ttl: int = Field(default=900)              # 15 minutes
    refresh_token_ttl: int = Field(default=60 * 60 * 24 * 30)       # 30-day sliding
    refresh_token_absolute_ttl: int = Field(default=60 * 60 * 24 * 90)  # 90-day cap
    mfa_pending_ttl: int = Field(default=300)               # 5 minutes
    reset_token_ttl: int = Field(default=600)               # 10 minutes
    jwt_leeway: int = Field(default=30)                     # clock-skew tolerance

    # ---- Refresh cookie (M2, decision B) -------------------------------------
    refresh_cookie_name: str = Field(default="velora_refresh")
    refresh_cookie_secure: bool = Field(default=True)       # set false only for plain-HTTP local dev
    refresh_cookie_samesite: str = Field(default="strict")
    refresh_cookie_domain: Optional[str] = Field(default=None)
    # Path-scoped so the browser only sends the refresh token to the auth routes.
    refresh_cookie_path: str = Field(default="/api/v1/auth")

    # ---- CORS (development only) ---------------------------------------------
    # Empty by default, and DELIBERATELY so: in production the frontend is served
    # same-origin behind the reverse proxy (``/api/*`` -> this API, everything
    # else -> the Next app), so the browser never makes a cross-origin request
    # and no CORS layer is mounted at all (see App/Main.py). Set this ONLY for
    # local development, where the Next dev server (:3000) and this API (:8000)
    # are different origins. Parsed as a JSON list, e.g.
    #   VELORA_CORS_ALLOW_ORIGINS='["http://localhost:3000"]'
    cors_allow_origins: list[str] = Field(default_factory=list)

    # ---- MFA (TOTP) ----------------------------------------------------------
    mfa_issuer: str = Field(default="Velora")
    # Fernet key (urlsafe base64, 32 bytes) used to encrypt mfa_secret at rest.
    mfa_encryption_key: Optional[str] = Field(default=None)
    mfa_recovery_code_count: int = Field(default=10)

    # ---- Login lockout / rate limiting ---------------------------------------
    login_max_failures: int = Field(default=5)
    lockout_base_seconds: int = Field(default=60)           # exponential backoff base
    lockout_max_seconds: int = Field(default=3600)
    rate_limit_enabled: bool = Field(default=True)

    # ---- M5 model platform ---------------------------------------------------
    # Root of the model-artifact store (JSON scorecards). Defaults under the
    # git-ignored Secrets dir; production points this at object storage via a
    # different ArtifactStore implementation behind the same interface.
    artifact_store_dir: str = Field(default="Secrets/model_artifacts")


settings = Settings()
