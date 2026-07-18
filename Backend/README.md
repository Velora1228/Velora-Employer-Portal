# Velora Backend — M1 (Data Model, RLS) + M2 (Auth & API) + M3 (Employee Domain) + M4 (Assessment & Decision) + M5 (ML Scoring Platform)

**M1** delivers the persistence foundation: schema, PostgreSQL Row-Level Security
tenant isolation, append-only audit, the decision-time feature snapshot table,
the RLS-aware session mechanism, and seed data.

**M2** adds the authenticated HTTP layer on top: a FastAPI app with JWT auth
(Ed25519), RBAC, rotating refresh tokens with reuse detection, MFA (TOTP),
password reset/bootstrap flows, and — critically — a single choke-point that
derives the RLS session context from verified token claims. See
`Docs/M2-auth-rbac-design.md` and `Docs/M2-implementation-plan.md`.
**M3** adds the employee-data domain (`/api/v1/employees`): lifecycle
(create/update/deactivate/archive as soft states), employment history, a shared
validation core, keyset-paginated search/filter, an aggregated read-only profile,
and idempotent **CSV bulk import** (validate-all-then-apply, atomic). See
`Docs/M3-employee-domain-design.md`. Protected characteristics stay on their
compliance-only quarantine — the employee path never touches them.

**M4** adds the assessment & decision domain: super_admin **company onboarding**
with immutable, versioned **policy** provisioning (`/api/v1/companies`,
`/api/v1/policy`); advance-request intake (`/api/v1/requests`); the
**recommendation engine** (corrected sequence: eligibility → score → horizon cap
→ affordability on the *final* period → amount → approval class) writing a frozen
`recommendation_features` snapshot per decision; a **scoring interface** with a
deterministic heuristic v0 behind it (the M5 seam); and the **human decision /
override** workflow that creates the resulting obligation (wired back via
`source_recommendation_id`, closing the affordability loop) and materializes the
repayment schedule. See `Docs/M4-recommendation-engine-design.md`. The engine
path is physically denied protected characteristics — asserted in the snapshot.

**M5** turns scoring into a **production ML platform** while the heuristic stays
champion (no trained model ships until M6 labels mature): a pluggable scoring
**provider** abstraction (heuristic / JSON-scorecard / calibrated); a **model
registry** with a single-active-per-scope guarantee and register→promote→retire→
rollback (`/api/v1/models`, super_admin); an **artifact store** (JSON scorecards,
never pickles); **shadow scoring** (champions + challengers recorded per request,
never affecting the decision); a **feature library** so train and serve compute
identical features; an offline **distillation trainer** over the frozen snapshots;
and **monitoring** — train/serve **skew** (recompute-from-raw) and **PSI drift**.
See `Docs/M5-ml-scoring-platform-design.md`.

Repayment-outcome / label capture, continuous learning, and portfolio analytics
(M6) — which begin the real training lifecycle on production outcomes — are still
to come.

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

## Running the API (M2)
```bash
# 5) Generate a dev JWT keypair (git-ignored) and an MFA encryption key.
#    See .env.example for one-liners; point VELORA_JWT_*_PATH + VELORA_MFA_ENCRYPTION_KEY at them.
mkdir -p Secrets   # keys land here; the directory is git-ignored — NEVER commit private keys

# 6) Launch the API
uvicorn App.Main:app --reload
# OpenAPI docs at http://127.0.0.1:8000/docs ; health at /api/v1/health
```

### Auth flow (bootstrap → first login)
1. `POST /api/v1/auth/login` with the bootstrap super_admin → `password_reset_required` + a `reset_token`.
2. `POST /api/v1/auth/password/forced-reset` with `{reset_token, new_password}` → access token (+ refresh cookie).
3. Use `Authorization: Bearer <access>` for resource calls; `POST /api/v1/auth/refresh` rotates via the httpOnly cookie.
4. Optional MFA: `POST /auth/mfa/enroll/start` → scan the `otpauth://` URI → `POST /auth/mfa/enroll/verify {code}`.

Access tokens are short-lived (15 min) and Ed25519-signed; the **private key
stays on this service**, other services verify with the public key only. Refresh
tokens are opaque, DB-backed, and rotate on every use (reuse ⇒ the whole token
family is revoked). See `.env.example` for all M2 settings.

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
App/Core     config, enums, security (Argon2 + token hashing), keys, jwt, mfa,
             rbac, context (Principal), errors, ratelimit, password_policy
App/Db       base (mixins), session (RLS context), models/
App/Services auth_service, user_service, audit_service, notifier,
             employee_service, employee_validation, csv_import_service
App/Api      Deps (the auth/RLS choke-point), V1/ routers (Auth, Users,
             Employees, Compliance, Health)
App/Schemas  Pydantic request/response DTOs
App/Main.py  FastAPI app factory
Alembic      env.py + versions/0001..0006
Infra        provision_roles.sql (run once, superuser)
Secrets/     git-ignored JWT keypair (dev)
Tests        RLS isolation, monitor lockout, audit immutability, migration round-trip,
             + M2: jwt/mfa/rbac units, login/refresh/mfa/password flows, authz matrix,
             and the auth×RLS security invariants
```
