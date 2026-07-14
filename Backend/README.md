# Velora Backend — M1 (Data Model, RLS & Migrations)

This milestone delivers the persistence foundation only: schema, PostgreSQL
Row-Level Security tenant isolation, append-only audit, the decision-time
feature snapshot table, the RLS-aware session mechanism, seed data, and the
tests that prove isolation and immutability. **No API, auth, engine, or ML yet**
(those are M2–M5).

## Requirements
- PostgreSQL 13+ (uses `gen_random_uuid()`; `pgcrypto` ensured by migration).
- Python 3.11+ recommended.

## One-time setup
```bash
# 1) Provision DB roles (as a superuser). Edit the DB name if not "velora".
psql -d velora -f Infra/provision_roles.sql

# 2) Install deps
pip install -e ".[dev]"

# 3) Point config at your DB (prefix VELORA_)
cp .env.example .env   # then edit

# 4) Run migrations (connects as velora_migrate / BYPASSRLS)
alembic upgrade head
```
The seed prints a generated super_admin password unless
`VELORA_BOOTSTRAP_ADMIN_PASSWORD` is set; first login is force-reset.

## Tests
Tests need a disposable Postgres and truncate tenant data between cases — use a
dedicated test database, never a real one.
```bash
pytest
```
If no DB is reachable, the suite skips (it will not fail).

## The tenant-isolation contract (how RLS works here)
- App traffic connects as `velora_app` (`NOBYPASSRLS`). Every transaction sets
  `app.current_company_id` (and optionally `app.is_super_admin`,
  `app.access_context`, `app.auth_lookup`) via `SET LOCAL`
  (`App/Db/session.py`). A missing/forgotten filter therefore leaks nothing —
  the database enforces the boundary.
- Migrations/seed connect as `velora_migrate` (`BYPASSRLS`).
- `employee_monitor_attributes` (protected characteristics) is readable only
  under `access_context in ('bias_audit','compliance')` or by `super_admin`.
- `audit_logs` / `access_audit` are append-only (no UPDATE/DELETE grant + a
  blocking trigger).

## Layout
```
App/Core     config, enums, security (Argon2), policy defaults
App/Db       base (mixins), session (RLS context), models/
Alembic      env.py + versions/0001..0004
Infra        provision_roles.sql (run once, superuser)
Tests        RLS isolation, monitor lockout, audit immutability, migration round-trip
```
