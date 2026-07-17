# Velora M2 — File-by-File Implementation Plan

**Status:** PLAN — awaiting approval. No implementation code yet.
**Companion to:** `Docs/M2-auth-rbac-design.md` (architecture approved).
**Approved decisions:** A) EdDSA/Ed25519 signing (RS256 fallback), FastAPI holds the private key, services verify with public key only. B) Refresh tokens in secure httpOnly cookies, short-lived access tokens, rotation + reuse detection. C) Reuse existing `AuditAction` members with structured detail payloads (no enum expansion).

Conventions honored throughout: **Capitalized directories, lowercase filenames** (matches `App/Core/config.py`); migrations are raw-SQL `op.execute` chained by revision (matches `0001`–`0004`); tests run against real Postgres and **skip** cleanly when none is reachable (matches `Tests/conftest.py`); PG enums are created only in migration `0001` and bound via `App/Db/models/_types.py:pg_enum` (no new enum types in M2).

---

## A. Dependency changes (`pyproject.toml` — MODIFIED)

Add to `dependencies`:
- `fastapi>=0.110` — HTTP framework.
- `uvicorn[standard]>=0.29` — ASGI server (dev/run).
- `pyjwt[crypto]>=2.8` — JWT encode/decode; the `[crypto]` extra pulls `cryptography`, which provides **Ed25519** (EdDSA) and RS256. Ed25519 is the primary; RS256 is the documented fallback if a deployment target lacks EdDSA.
- `pyotp>=2.9` — RFC-6238 TOTP.
- `python-multipart>=0.0.9` — form parsing (login form / OAuth2 password form support).

Add to `[project.optional-dependencies].dev`:
- `httpx>=0.27` — drives FastAPI `TestClient` for API-level tests.

No change to `requires-python` (3.11+) or the two-URL DB config model.

---

## B. New files (grouped by layer, in dependency order)

### Core primitives — `App/Core/`
1. **`keys.py`** — load/validate the Ed25519 (or RS256) key material from config; expose the active signing key + `kid`, and the public-key set (JWKS-shaped) for verifiers. Central place for key rotation. *Why separate:* keeps key I/O out of the token codec and lets the ML service (M5) import only the public side.
2. **`jwt.py`** — `encode()`/`decode()` for the four token types (`access|refresh-context|mfa|reset`). Pins the algorithm (rejects `alg:none`/confusion), sets/validates `iss`,`aud`,`typ`,`kid`,`exp`,`nbf`,`jti`, applies clock-skew leeway. Pure functions over claims; no DB, no HTTP.
3. **`mfa.py`** — TOTP secret generation, `otpauth://` provisioning URI, code verification with a tight drift window, recovery-code generation/hash/verify. A `method` abstraction (`totp` now, `webauthn` reserved).
4. **`password_policy.py`** — strength rules + reuse/history check helpers. (Argon2 hashing stays in the existing `security.py`; this module is policy only.)
5. **`context.py`** — `Principal` and `RequestContext` dataclasses: the verified security identity (`user_id, company_id, role, perms, is_super_admin, amr, token_version, access_context`). The one object every downstream layer trusts.
6. **`rbac.py`** — the permission catalog (string constants) + the `role → frozenset[permission]` map + `has_permission()` / `require(...)` helpers. Single source of truth for authorization.
7. **`errors.py`** — typed `AppError` hierarchy (`AuthError`, `PermissionError`, `LockedError`, `MfaRequired`, `ResetRequired`, …) + FastAPI exception handlers emitting uniform, enumeration-safe problem responses.
8. **`ratelimit.py`** — a small limiter interface + in-process implementation (Redis-swappable later) for login / MFA / reset throttling and lockout backoff.

### Persistence additions — `App/Db/`
9. **`models/auth.py`** — new SQLAlchemy models: `RefreshToken`, `PasswordResetToken`, `MfaRecoveryCode` (all `TenantScoped`+`UUIDPk`+`Timestamps`, following M1 mixins). Registered in `models/__init__.py`.

### Application layer — `App/`
10. **`Main.py`** — app factory: instantiate FastAPI, register middleware (request-id, security headers, error handlers), include the v1 router, set OpenAPI metadata. Exposes `app` for uvicorn and `TestClient`.
11. **`Api/__init__.py`**, **`Api/V1/__init__.py`** — package markers.
12. **`Api/Deps.py`** — **the security choke-point.** `get_current_principal` (verify access token → `Principal`, enforce `token_version`), `get_db` (open request-scoped `velora_app` session, `SET LOCAL` from the Principal, commit/rollback/close), `db_with_context(access_context=…)` variant for compliance/bias routes, and `require_permission(...)` dependency factory.
13. **`Api/V1/Router.py`** — aggregates the v1 routers under `/api/v1`.
14. **`Api/V1/Health.py`** — `GET /health` (liveness), `GET /health/db` (readiness round-trip).
15. **`Api/V1/Auth.py`** — all `/auth/*` endpoints (login, mfa/verify, refresh, logout, logout-all, password change/forgot/reset, mfa enroll/verify/disable, me).
16. **`Api/V1/Users.py`** — `/users/*` admin endpoints (create/list/get/patch/reset-password/deactivate).

### Services — `App/Services/`
17. **`auth_service.py`** — orchestration for login, MFA challenge/verify, refresh+rotate (with reuse detection → family revocation), logout(-all), and the three password flows. Owns the DB session it is handed; contains no HTTP knowledge.
18. **`user_service.py`** — user create/invite, list/get, role & `is_active` updates, admin-forced reset, deactivate (+ session revocation).
19. **`audit_service.py`** — the single writer to append-only `audit_logs` / `access_audit`, using existing `AuditAction` members with structured JSON detail (Decision C).
20. **`notifier.py`** — `Notifier` interface + `LoggingNotifier` (email/SMS provider swappable later) for reset/invite/MFA delivery.

### Schemas — `App/Schemas/`
21. **`common.py`** — shared response envelopes / error shape / pagination.
22. **`auth.py`** — request/response DTOs for every `/auth` endpoint (login result union, token responses, mfa enroll, password flows).
23. **`user.py`** — user create/update/read DTOs (role, status; never exposes `password_hash`/`mfa_secret`).

### Migration — `App/../Alembic/versions/`
24. **`0005_auth.py`** — see §D.

### Tests — `Tests/`
25. **`test_jwt.py`**, **`test_mfa.py`**, **`test_rbac.py`** — unit tests for the crypto/authorization primitives.
26. **`test_auth_login.py`**, **`test_auth_refresh.py`**, **`test_auth_mfa.py`**, **`test_password_flows.py`** — API-level integration tests via `TestClient`.
27. **`test_authz_matrix.py`** — role × permission enforcement matrix.
28. **`test_rls_auth_integration.py`** — security invariants: tenant isolation driven through `Deps`, `auth_lookup` scope confinement, `access_context` gate + `access_audit` write, no client-controlled context.

---

## C. Existing files to be MODIFIED

| File | Change | Purpose |
|---|---|---|
| `pyproject.toml` | Add runtime + dev deps (§A) | Pull in FastAPI/JWT/TOTP/httpx. |
| `App/Core/config.py` | Add settings: signing alg + key paths/`kid`, access/refresh/mfa/reset TTLs, cookie flags (name, `Secure`, `SameSite`, path), `token_issuer`/`token_audience`, MFA issuer label, lockout thresholds, `mfa_encryption_key`, rate-limit config | Configuration for all M2 behavior; keys/secrets from env, distinct from DB creds. |
| `App/Core/security.py` | Keep Argon2 as-is; add password-hash *usage* seam if we split (import-compatible) | Preserve M1's dependency-light hashing (seed migration must keep importing it). No behavioral change. |
| `App/Db/models/user.py` | Add columns: `failed_login_count`, `locked_until`, `mfa_enrolled_at`, `token_version`; treat `mfa_secret` as encrypted-at-rest | Support lockout, global revocation (`token_version`), MFA enrollment state; mirror the DDL in `0005`. |
| `App/Db/models/__init__.py` | Import + `__all__` the three new auth models | Register on `Base.metadata` (M1 pattern). |
| `App/Db/session.py` | Add a request-scoped session helper/generator that applies `SET LOCAL` from a `Principal` (keep `tenant_session` context manager for scripts/tests) | Bridge M1's RLS mechanism into FastAPI's dependency lifecycle without duplicating the GUC logic. |
| `Backend/.env.example` | Add the new env keys (signing key location, TTLs, cookie/domain, MFA issuer, encryption key) with safe placeholders | Operators can configure M2; documents required secrets. |
| `Backend/README.md` | Add "Running the API" (uvicorn), the login→reset→MFA flow, and the new env vars | Keep the runbook accurate (M1 README is the precedent). |

No changes to migrations `0001`–`0004`, to the RLS predicates in `0003` (M2 only *adds* policies in `0005`), or to `enums.py` (Decision C).

---

## D. Migration added — `0005_auth.py` (`down_revision = "0004"`)

Raw-SQL `op.execute`, run as `velora_migrate` (BYPASSRLS), matching `0003`'s policy/grant style. Idempotent-friendly where practical (matches `0004`).

**Schema:**
1. `ALTER TABLE users ADD` `failed_login_count int NOT NULL DEFAULT 0`, `locked_until timestamptz`, `mfa_enrolled_at timestamptz`, `token_version int NOT NULL DEFAULT 0`.
2. Email normalization: functional unique index on `lower(email)` (or migrate column to `citext`) — **case-insensitive uniqueness**.
3. `CREATE TABLE refresh_tokens` — `id, user_id FK→users, company_id (nullable, same `super_admin OR company_id IS NOT NULL` CHECK as users), token_hash UNIQUE, family_id, issued_at, expires_at, revoked_at, replaced_by_id, user_agent, ip`.
4. `CREATE TABLE password_reset_tokens` — `id, user_id, company_id, token_hash UNIQUE, purpose, created_at, expires_at, used_at`.
5. `CREATE TABLE mfa_recovery_codes` — `id, user_id, company_id, code_hash, used_at`.

**RLS + grants (following `0003` exactly):**
6. `ENABLE` + `FORCE ROW LEVEL SECURITY` on all three tables.
7. Tenant policies (`USING (TENANT OR SUPER) WITH CHECK (TENANT OR SUPER)`) on all three.
8. **Narrow `auth_lookup` SELECT exceptions** on `refresh_tokens` and `password_reset_tokens` (mirrors `users_auth_lookup`) — by-hash resolution before tenant context; `mfa_recovery_codes` needs none (user identity known during MFA verify).
9. `GRANT SELECT, INSERT, UPDATE, DELETE` on the three tables to `velora_app`.

**`downgrade()`** drops policies, tables, index, and the four `users` columns in reverse — round-trip tested like M1.

---

## E. Implementation order (phased; each phase independently testable)

1. **Phase 0 — Foundation:** `pyproject.toml` deps, `config.py` settings, `Core/keys.py`. *Gate:* keys load; settings parse.
2. **Phase 1 — Crypto/authz primitives:** `jwt.py`, `mfa.py`, `password_policy.py`, `context.py`, `rbac.py`, `errors.py`, `ratelimit.py`. *Gate:* `test_jwt.py`, `test_mfa.py`, `test_rbac.py` pass (pure unit, no DB).
3. **Phase 2 — Persistence:** modify `user.py` + `models/auth.py` + `models/__init__.py`; write `0005_auth.py`; `alembic upgrade head`. *Gate:* migration up/down round-trips; new RLS policies exist.
4. **Phase 3 — Session bridge + services:** `session.py` request-scoped helper, `audit_service.py`, `notifier.py`, then `auth_service.py`, `user_service.py`. *Gate:* service-level tests against real Postgres.
5. **Phase 4 — HTTP layer:** `Schemas/*`, `Api/Deps.py`, `Api/V1/Health.py`, `Auth.py`, `Users.py`, `Router.py`, `Main.py`. *Gate:* app boots; `/health` + `/health/db` green.
6. **Phase 5 — API tests + invariants:** the integration suites in §B(26–28). *Gate:* full suite green, including security-invariant blockers.
7. **Phase 6 — Docs:** `.env.example`, `README.md`. *Gate:* fresh-clone runbook works end to end (login → forced reset → MFA enroll → authenticated call).

Rationale: primitives before persistence before orchestration before transport before tests — each layer only depends on layers already built and gated, so a failure is always localized to the phase in progress.

---

## F. Testing plan

Extends the M1 pattern: real-Postgres-or-skip, migrations-to-head fixture, per-test truncation. New API tests add a `TestClient` fixture and helpers to mint valid/invalid tokens and seed users of each role.

**Unit (no DB)** — `test_jwt.py`: tamper/expiry/`nbf`/wrong `aud`·`iss`/alg-confusion/`typ` misuse/`kid` selection. `test_mfa.py`: TOTP drift + replay, recovery-code hash/consume. `test_rbac.py`: full role×permission matrix.

**Integration (Postgres + TestClient)**
- `test_auth_login.py`: happy path; wrong password; inactive; locked; **enumeration parity** (timing/shape identical for unknown vs. wrong-password); lockout backoff.
- `test_password_flows.py`: forced first-login reset issues reset-only token and blocks resource access until changed; forgot always-200; reset token single-use + expiry; `token_version` bumped on change (invalidates old access tokens).
- `test_auth_refresh.py`: rotation issues new token; **reuse of a rotated token revokes the whole family**; expired/revoked refused; cookie flags (`httpOnly`,`Secure`,`SameSite`) asserted.
- `test_auth_mfa.py`: enroll→verify→activate; login with MFA yields only an mfa-pending token; pending token can access no resources; TOTP and recovery-code paths; recovery code single-use.
- `test_authz_matrix.py`: representative endpoints per role → allowed/denied.

**Security invariants (release blockers)** — `test_rls_auth_integration.py`
- Tenant-A token cannot read tenant-B data (driven through `Deps` so `SET LOCAL` derivation is exercised, not bypassed).
- `auth_lookup` context can only `SELECT` `users`/token tables — cannot read other tenant tables and cannot `UPDATE`.
- `employee` role cannot reach `employee_monitor_attributes`; `compliance_officer` on a designated route **can**, and the read writes an `access_audit` row.
- No endpoint derives `access_context`/`is_super_admin` from client input (targeted tests + review checklist).
- Ownership: `employee` reads only their own records.

**Target:** ~25–35 new cases on top of M1's 8. CI/local recipe unchanged — provision roles, point the two `VELORA_*` URLs at a disposable DB, `alembic upgrade head`, `pytest`.

---

## G. Deliverables at M2 completion
- Bootable FastAPI app (`uvicorn App.Main:app`) with OpenAPI docs.
- Migration `0005` applied; new auth tables under RLS.
- Full auth/RBAC surface (§B endpoints) enforcing tenancy via the M1 RLS mechanism through a single choke-point.
- Green test suite including security-invariant blockers.
- Updated `.env.example` + README runbook.
- One git commit for review (not pushed unless you ask), message summarizing M2.
```
```

---

### Open confirmations before I build
1. **Key material for dev:** generate an Ed25519 keypair into a git-ignored local path and reference it from `.env` (private key never committed)? That's my default.
2. **Email normalization:** `lower(email)` functional unique index (lower-risk, no data migration) vs. converting the column to `citext`? I lean functional index.
3. Anything you want **descoped from M2** to keep the first cut lean (e.g., defer `logout-all`, rate-limiter backend, or admin user-management endpoints to a follow-up)?
