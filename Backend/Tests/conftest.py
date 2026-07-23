"""Test fixtures for the M1 data layer.

These tests exercise real PostgreSQL behavior (RLS, triggers) and therefore need
a live, throwaway Postgres database — and they TRUNCATE it between every test.
To make that safe by default, the suite runs against dedicated *test* database
URLs and refuses to run against anything that isn't obviously disposable.

DB selection (highest precedence first):
    1. VELORA_TEST_DATABASE_URL / VELORA_TEST_MIGRATE_DATABASE_URL   (preferred)
    2. VELORA_DATABASE_URL / VELORA_MIGRATE_DATABASE_URL             (fallback)
The resolved target's database name must contain "test" (e.g. ``velora_test``),
otherwise the session aborts before any table is truncated (see
``pytest_configure`` below). Set VELORA_ALLOW_DESTRUCTIVE_TESTS=1 only to
deliberately override that guard (e.g. an ephemeral CI database whose name does
not contain "test").

If no DB is reachable the whole suite is skipped rather than failing, so
`pytest` is safe to run anywhere.

Setup:
    psql -f Infra/provision_roles.sql          # once, as superuser
    createdb velora_test                        # a disposable database
    # then, in .env (see .env.example):
    #   VELORA_TEST_DATABASE_URL=...velora_test          # velora_app role
    #   VELORA_TEST_MIGRATE_DATABASE_URL=...velora_test  # velora_migrate role
    pytest
"""
import contextlib
import os
import re
import sys
import uuid

import pytest
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Prefer the dedicated test DB URLs BEFORE settings is instantiated, so that both
# the test-owned engines here AND the application's own session engine (used by
# the TestClient) resolve to the disposable test database — never the dev DB.
for _base in ("DATABASE_URL", "MIGRATE_DATABASE_URL"):
    _test_val = os.environ.get("VELORA_TEST_" + _base)
    if _test_val:
        os.environ["VELORA_" + _base] = _test_val

from App.Core.config import settings  # noqa: E402

# Tables truncated between tests (children first is unnecessary with CASCADE).
_RESET_TABLES = "companies"


def _database_name(url: str) -> str:
    """The database name from a SQLAlchemy URL: the path after the last '/',
    minus any query string."""
    tail = url.rsplit("/", 1)[-1] if url else ""
    return tail.split("?", 1)[0]


def _is_disposable(url: str) -> bool:
    """A target is treated as disposable iff its database name contains 'test'
    (case-insensitive), e.g. ``velora_test``."""
    return bool(re.search("test", _database_name(url), re.IGNORECASE))


def pytest_configure(config):
    """Fail fast BEFORE any fixture runs if the suite is pointed at a database
    that is not obviously disposable.

    The autouse ``_clean`` fixture TRUNCATEs the target between every test, so
    running against the dev/prod database would silently and irreversibly
    destroy its data. This hook runs at configure time — before collection, and
    before any engine is created or any table is truncated — so a misconfigured
    run aborts with a clear message instead of wiping data. Bypass only with an
    explicit VELORA_ALLOW_DESTRUCTIVE_TESTS opt-in."""
    if os.environ.get("VELORA_ALLOW_DESTRUCTIVE_TESTS", "").lower() in (
        "1", "true", "yes",
    ):
        return
    for label, url in (
        ("VELORA_MIGRATE_DATABASE_URL", settings.migrate_database_url),
        ("VELORA_DATABASE_URL", settings.database_url),
    ):
        if not _is_disposable(url):
            raise pytest.UsageError(
                "Refusing to run the destructive test suite: %s points at "
                "database %r, which does not look disposable (its name must "
                "contain 'test', e.g. 'velora_test'). Point "
                "VELORA_TEST_DATABASE_URL / VELORA_TEST_MIGRATE_DATABASE_URL at "
                "a disposable database, or set VELORA_ALLOW_DESTRUCTIVE_TESTS=1 "
                "to override." % (label, _database_name(url))
            )


def _label_def_json():
    """The seeded label definition config as JSON (kept in sync with 0011/defaults)."""
    import json

    from App.Core.label_defaults import DEFAULT_LABEL_DEFINITION

    return json.dumps(DEFAULT_LABEL_DEFINITION)


@pytest.fixture(scope="session")
def migrate_engine():
    engine = create_engine(settings.migrate_database_url, future=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        pytest.skip("No Postgres reachable for migrate role: %s" % exc)
    return engine


@pytest.fixture(scope="session")
def app_engine():
    engine = create_engine(settings.database_url, future=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        pytest.skip("No Postgres reachable for app role: %s" % exc)
    return engine


@pytest.fixture(scope="session", autouse=True)
def _migrated(migrate_engine):
    """Bring the schema to head once for the test session."""
    from alembic import command
    from alembic.config import Config

    ini = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg = Config(ini)
    cfg.set_main_option(
        "script_location",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Alembic")),
    )
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean(migrate_engine, _migrated):
    """Reset tenant data before each test (migrate role bypasses RLS).

    ``model_versions`` is global infrastructure (no FK to companies, so the
    companies CASCADE does not touch it). Registry tests mutate it (promote/
    retire), so we also reset it to the canonical seed — a single active
    ``heuristic-v0`` — so every test starts from the same model state."""
    with migrate_engine.begin() as conn:
        conn.execute(text("TRUNCATE %s RESTART IDENTITY CASCADE" % _RESET_TABLES))
        conn.execute(text("TRUNCATE model_versions RESTART IDENTITY CASCADE"))
        conn.execute(text(
            "INSERT INTO model_versions "
            "(version_label, model_kind, status, feature_lib_version) "
            "VALUES ('heuristic-v0', 'heuristic', 'active', '0.0.0')"))
        # label_definitions is global (M6) — like model_versions the companies
        # CASCADE misses it; reset to the seeded active v1 so label/training tests
        # start from one canonical definition.
        # Global M6 modelling tables (cascade to their children); reset before
        # re-seeding label_definitions since members/evaluations FK-reference them.
        conn.execute(text("TRUNCATE model_evaluations RESTART IDENTITY CASCADE"))
        conn.execute(text("TRUNCATE training_datasets RESTART IDENTITY CASCADE"))
        conn.execute(text("TRUNCATE label_definitions RESTART IDENTITY CASCADE"))
        conn.execute(text(
            "INSERT INTO label_definitions (version, is_active, config_json, notes) "
            "VALUES (1, true, CAST(:cfg AS jsonb), 'seeded default (M6)')"),
            {"cfg": _label_def_json()})
    yield


@contextlib.contextmanager
def app_context(
    app_engine,
    company_id=None,
    is_super=False,
    access_context=None,
    auth_lookup=False,
):
    """Open an app-role transaction with RLS GUCs set (mirrors session.py)."""
    conn = app_engine.connect()
    trans = conn.begin()
    conn.execute(
        text("SELECT set_config('app.current_company_id', :v, true)"),
        {"v": str(company_id) if company_id else ""},
    )
    conn.execute(
        text("SELECT set_config('app.is_super_admin', :v, true)"),
        {"v": "true" if is_super else "false"},
    )
    conn.execute(
        text("SELECT set_config('app.access_context', :v, true)"),
        {"v": access_context or ""},
    )
    conn.execute(
        text("SELECT set_config('app.auth_lookup', :v, true)"),
        {"v": "true" if auth_lookup else "false"},
    )
    try:
        yield conn
        trans.commit()
    except Exception:
        trans.rollback()
        raise
    finally:
        conn.close()


def make_company(migrate_engine, name=None):
    name = name or ("Co-" + uuid.uuid4().hex[:8])
    with migrate_engine.begin() as conn:
        row = conn.execute(
            text("INSERT INTO companies (name) VALUES (:n) RETURNING id"),
            {"n": name},
        ).first()
    return row[0]


def make_employee(migrate_engine, company_id, external_id="E1"):
    with migrate_engine.begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO employees "
                "(company_id, employee_external_id, date_of_joining, employment_type) "
                "VALUES (:c, :x, '2024-01-01', 'full_time') RETURNING id"
            ),
            {"c": str(company_id), "x": external_id},
        ).first()
    return row[0]


def set_employee(migrate_engine, employee_id, **cols):
    """Update arbitrary employee columns (migrate role bypasses RLS)."""
    assigns = ", ".join("%s = :%s" % (k, k) for k in cols)
    params = {k: v for k, v in cols.items()}
    params["id"] = str(employee_id)
    with migrate_engine.begin() as conn:
        conn.execute(text("UPDATE employees SET %s WHERE id = :id" % assigns), params)


def make_company_with_policy(migrate_engine, name=None):
    """A company whose default policy (v1) has been provisioned — the state the
    engine requires. Mirrors what super_admin onboarding does."""
    from App.Db.session import tenant_session
    from App.Services import policy_service

    cid = make_company(migrate_engine, name)
    with tenant_session(cid, is_super_admin=True) as db:
        policy_service.provision_default_policy(db, cid)
    return cid


DEFAULT_PASSWORD = "Sup3rSecret!!42"


def make_user(
    migrate_engine,
    company_id,
    email,
    role,
    *,
    password=DEFAULT_PASSWORD,
    is_active=True,
    must_reset_password=False,
    mfa_enabled=False,
    employee_id=None,
):
    """Insert a user (migrate role bypasses RLS). Returns the new user id."""
    from App.Core.security import hash_password

    with migrate_engine.begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO users "
                "(company_id, email, password_hash, role, is_active, "
                " must_reset_password, mfa_enabled, employee_id) "
                "VALUES (:c, :e, :h, CAST(:r AS user_role), :act, :mrp, :mfa, :emp) "
                "RETURNING id"
            ),
            {
                "c": str(company_id) if company_id else None,
                "e": email.lower(),
                "h": hash_password(password),
                "r": role,
                "act": is_active,
                "mrp": must_reset_password,
                "mfa": mfa_enabled,
                "emp": str(employee_id) if employee_id else None,
            },
        ).first()
    return row[0]


@pytest.fixture
def client(app_engine, migrate_engine, _migrated):
    """A FastAPI TestClient (skips if no DB, via app_engine)."""
    from fastapi.testclient import TestClient

    from App.Main import app

    return TestClient(app)


def login(client, email, password=DEFAULT_PASSWORD):
    """POST /auth/login and return the parsed JSON body."""
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    ).json()


def bearer(access_token):
    return {"Authorization": "Bearer %s" % access_token}


def access_for(client, email, password=DEFAULT_PASSWORD):
    """Convenience: log in and return the access token (assumes no MFA/reset)."""
    return login(client, email, password)["access_token"]


def principal_for(role, company_id, *, employee_id=None, user_id=None, is_super=False):
    """Build a verified-identity Principal for service-level tests (bypasses HTTP).

    Mirrors what Api/Deps assembles from a token so services can be exercised
    directly inside a tenant_session, without minting JWTs."""
    import uuid as _uuid

    from App.Core.context import Principal
    from App.Core.enums import UserRole
    from App.Core.rbac import permissions_for

    role = role if isinstance(role, UserRole) else UserRole(role)
    return Principal(
        user_id=user_id or _uuid.uuid4(),
        role=role,
        perms=permissions_for(role),
        token_version=0,
        company_id=company_id,
        employee_id=employee_id,
        is_super_admin=is_super or role == UserRole.SUPER_ADMIN,
    )
