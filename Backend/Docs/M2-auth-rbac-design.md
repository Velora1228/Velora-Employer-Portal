# Velora M2 — Authentication, Authorization & API Foundation

**Status:** DESIGN — awaiting approval. No implementation code yet.
**Author:** Architecture review
**Depends on:** M1 (`ccc3a2e`) — data model, RLS tenant isolation, append-only audit.
**Milestone goal:** Turn the *structural* security built in M1 (RLS reads session GUCs) into a *live, authenticated* system: a FastAPI application that authenticates users, authorizes actions by role/permission, and populates the RLS session context from verified token claims — so tenancy and the protected-attribute lockout hold on real traffic.

---

## 0. Scope

### In scope for M2
- FastAPI application skeleton, request lifecycle, error model, health checks.
- Login / logout, JWT access tokens, DB-backed rotating refresh tokens.
- RBAC: permission catalog + role→permission mapping, enforcement dependencies.
- The **choke-point dependency** that both authorizes a request and derives the RLS GUCs (`app.current_company_id`, `app.is_super_admin`, `app.access_context`) from verified claims — never from client input.
- Forced first-login password reset (`must_reset_password`), self-service forgot-password, admin-forced reset.
- MFA (TOTP) — fully designed; enrollment + login challenge + recovery codes implemented, WebAuthn scaffolded only.
- Auth-related schema additions (refresh/reset/recovery tables, lockout columns) + migrations + RLS policies/grants for them.
- Auth event auditing into the existing append-only `audit_logs`.
- Security regression tests as first-class CI gates (M1 pattern).

### Explicitly out of scope for M2 (named so the boundary is clear)
- SSO / SAML / OIDC federation, SCIM provisioning.
- WebAuthn/passkey *implementation* (interface reserved; not built).
- The recommendation policy engine (M4) and ML `/score` service (M5) — M2 only defines the **token contract** those services will verify.
- Frontend (M7). M2 ships API + OpenAPI contract only.
- Fine-grained ABAC / attribute policies beyond role + ownership + tenant.

---

## 1. Overall architecture

M2 introduces the HTTP layer on top of the M1 persistence layer, organised as a modular monolith with clean seams between transport, orchestration, and persistence.

```
HTTP request
   │
   ▼
FastAPI app (Main.py)
   │  middleware: request-id, security headers, error handling, structured logging
   ▼
Api/V1 routers ── Pydantic Schemas (validation/serialization at the boundary)
   │
   ▼
Api/Deps.py  ─────────────────────────────────────────────────────────┐
   │  authenticate → build Principal → derive RLS context →            │  the single
   │  open request-scoped tenant DB session with SET LOCAL applied     │  security choke-point
   ▼                                                                   │
Services/ (Auth, User, Audit)  ── pure orchestration, no HTTP knowledge │
   │                                                                   │
   ▼                                                                   ┘
Db/ (M1: models, session, RLS)  ── velora_app role, RLS-enforced
```

**Layering rules**
- Routers do transport only (parse, call service, shape response). No business logic, no raw SQL.
- Services own orchestration and own the DB session lifecycle they are handed. They never read HTTP objects.
- All tenant/role/context values that touch the database originate from **verified token claims resolved in `Deps.py`**, not from request bodies, headers, or query params. This is the property that keeps the M1 RLS guarantee intact.

**Key architectural principle — one choke-point.** Authorization (who may call this) and tenancy (which rows the DB will expose) are decided in the *same* dependency, from the *same* verified `Principal`. They cannot drift apart because there is exactly one place that maps a token to `(company_id, is_super_admin, access_context)` and opens the DB session with those GUCs.

---

## 2. Authentication flow

### 2.1 Identity resolution before tenant context exists (the login bootstrap problem)
Login must find a user by email *before* we know their tenant — but `velora_app` is RLS-enforced and every tenant table filters on `app.current_company_id`. M1 already solved this: the `users_auth_lookup` policy permits a **SELECT-only** read of `users` when `app.auth_lookup = 'true'`. M2 uses that context for exactly one query (email → user row) and nothing else. Because no other table has an `auth_lookup` exception, a compromised/buggy login path is structurally confined to reading the `users` table.

### 2.2 Password login (happy path)
1. `POST /auth/login {email, password}`.
2. Open a DB session in **auth-lookup context** (`auth_lookup=true`, no company). Look up user by normalized email.
3. **Anti-enumeration:** if no user (or inactive), still perform a dummy Argon2 verify against a constant hash so response time and shape are identical; return the same generic 401.
4. `verify_password(stored_hash, password)`. On success, `needs_rehash()` → transparently re-hash and persist (in a full tenant session once company is known).
5. Branch on account state, in this order:
   - `is_active == false` → 401 generic.
   - lockout active (`locked_until > now`) → 423 Locked (generic-safe message).
   - `must_reset_password == true` → **do not issue full tokens.** Issue a single-purpose **reset token** (see §5). Response: `{status: "password_reset_required", reset_token}`.
   - `mfa_enabled == true` → **do not issue full tokens.** Issue a short-lived **MFA-pending token** (see §6). Response: `{status: "mfa_required", mfa_token}`.
   - otherwise → issue access + refresh (§4), write `login` audit row, update `last_login_at`, reset `failed_login_count`.
6. On failure: increment `failed_login_count`; at threshold set `locked_until` (exponential backoff). Write a failed-login audit row. Return generic 401.

### 2.3 Token lifecycle at a glance
```
login ──password ok──▶ [reset?] ──▶ reset token ──change pw──▶ full tokens
                    ├─▶ [mfa?]   ──▶ mfa token   ──totp ok──▶ full tokens
                    └─▶ full tokens (access + refresh cookie)
access token (15m) expires ──▶ /auth/refresh (rotates refresh) ──▶ new access
logout ──▶ revoke current refresh family
```

---

## 3. Authorization (RBAC) model

### 3.1 Roles (from `UserRole`, unchanged)
`employee`, `hr_manager`, `finance_officer`, `company_admin`, `compliance_officer`, `super_admin`.

These are **not a strict linear hierarchy.** `compliance_officer` is orthogonal — it is the role that unlocks protected-characteristic data (via `access_context`), which even `company_admin` must not see. Modelling this as "admin > everyone" would be wrong and would break the M1 bias-attribute lockout. Therefore:

### 3.2 Permission-based RBAC (recommended over scattered role checks)
- Define a **permission catalog** (stable string constants), e.g. `user:read`, `user:manage`, `request:create`, `request:decide`, `recommendation:read`, `monitor:read`, `policy:manage`, `audit:read`.
- Define a **role → permissions** map in one module (`Core/Rbac.py`). Enforcement dependencies (`require_permission(...)`) consult the map; routes never hard-code role names.
- Why: auditable in one place, unit-testable as a matrix, and extensible toward custom/company-defined roles later without touching route code.

### 3.3 Three enforcement layers (defense in depth)
1. **Tenant (rows):** PostgreSQL RLS — automatic once `Deps.py` sets `current_company_id`. A forgotten `WHERE company_id=` leaks nothing.
2. **Action (verbs):** `require_permission("request:decide")` FastAPI dependency → 403 before the handler runs.
3. **Ownership (self-service):** the `employee` role may act only on *their own* records. RLS is company-level, not row-owner-level, so services add an explicit `employee_id == principal.employee_id` filter for self-service endpoints. Enforced in the service, covered by tests.

### 3.4 The `access_context` gate — server-derived only
The `app.access_context` GUC (`'bias_audit' | 'compliance'`) is what unlocks `employee_monitor_attributes` under the M1 `monitor_read` policy. **It is set by the route definition + role check, never by client input.** Only endpoints explicitly designated as compliance/bias-audit endpoints, called by a role holding `monitor:read`, cause `Deps.py` to open the DB session with an access context. Every such open also writes an `access_audit` row. This is the single most security-sensitive rule in M2 and gets dedicated tests.

### 3.5 super_admin & tenancy
`super_admin` has `company_id = NULL` and sets `is_super_admin=true` (RLS bypass within the M1 policies). To operate *on a specific tenant's data*, a super_admin must pass an explicit, audited target company (dedicated admin endpoint / `X-Target-Company-Id`), which `Deps.py` validates and records in `access_audit`. Default super_admin sessions do **not** silently scope to a tenant.

---

## 4. JWT access & refresh token strategy

### 4.1 Access token (stateless, short-lived)
- **Format:** JWT, **15-minute** TTL.
- **Signing (recommended):** asymmetric — **EdDSA (Ed25519)** or RS256 — with a `kid` header for rotation. Rationale: the ML service (M5) and any future service can verify tokens from a public key / JWKS without holding the signing secret. A shared HS256 secret would couple every verifier to the issuer's secret. M2 ships a small `Core/Jwt.py` abstraction; if we must start with HS256 for speed, the interface makes RS256/EdDSA a config change, not a rewrite. **Decision point A.**
- **Claims:**
  | claim | meaning |
  |---|---|
  | `iss`, `aud` | issuer + audience, both validated on decode |
  | `sub` | user id |
  | `company_id` | tenant (null for super_admin) |
  | `role` | `UserRole` value |
  | `perms` | optional flattened permission list (or resolved from role at verify time) |
  | `amr` | auth methods, e.g. `["pwd","otp"]` — records MFA satisfaction |
  | `tv` | token_version (see §11) — enables instant global revocation |
  | `typ` | `access` \| `refresh` \| `mfa` \| `reset` — token confusion prevention |
  | `jti`, `iat`, `exp`, `nbf` | standard |
- **Verification hardening:** pin the algorithm (reject `alg:none` and alg-confusion), validate `iss`/`aud`, enforce small clock-skew leeway, require `typ==access` on resource endpoints.

### 4.2 Refresh token (stateful, rotating — recommended over stateless)
- **Opaque** high-entropy random string; only its **SHA-256 hash** is stored (`refresh_tokens.token_hash`). The raw value is never persisted or logged.
- **Rotation with reuse detection:** each refresh issues a new token in the same `family_id` and marks the old one `replaced_by`. Presenting an already-rotated token = theft signal → **revoke the entire family** and audit. This is the enterprise-grade property a stateless JWT refresh cannot provide (no revocation, no breach detection).
- **TTL:** 30 days sliding, absolute cap (e.g. 90 days). Revoked on logout / password change / role change / deactivation.
- **Lookup before tenant context:** like login, `/auth/refresh` runs unauthenticated w.r.t. tenant. The `refresh_tokens` table gets a narrow **auth-lookup SELECT exception** (mirroring `users_auth_lookup`) so the by-hash lookup resolves `user_id`/`company_id`, after which the request switches to full tenant context. Lookup is by exact high-entropy hash, so the exception exposes nothing guessable.

### 4.3 Transport (recommended)
- **Refresh token:** `httpOnly`, `Secure`, `SameSite=Strict` cookie, path-scoped to `/auth/refresh`. Not readable by JS → XSS cannot exfiltrate it.
- **Access token:** returned in the response body, held in memory by the SPA (M7). Short TTL bounds XSS blast radius.
- **CSRF:** cookie-based refresh is protected by `SameSite=Strict` plus a double-submit CSRF token / required custom header on the refresh call. **Decision point B** (cookies-for-refresh vs. bearer-only for a pure API-token model).

---

## 5. Password reset & bootstrap flow

Three distinct flows, one shared password-change core (validate strength, check history, Argon2 hash, set `password_changed_at`, bump `token_version`, revoke all refresh families).

### 5.1 Forced first-login reset (bootstrap)
M1 seeds the super_admin with `must_reset_password=true`. On login (§2.2), instead of full tokens the server issues a **single-purpose reset token** (`typ=reset`, ~10 min) that authorizes *only* `POST /auth/password/change`. On success: clear `must_reset_password`, issue full tokens. The account cannot obtain resource access while `must_reset_password` is set.

### 5.2 Self-service "forgot password"
- `POST /auth/password/forgot {email}` → **always 200** (no enumeration). If the user exists, mint a single-use, short-TTL reset token; store its **hash** in `password_reset_tokens`; hand the raw token to a **pluggable `Notifier`** (see §13.7) — no email provider exists yet, so M2 ships a log/queue notifier behind the interface.
- `POST /auth/password/reset {token, new_password}` → look up by hash (auth-lookup exception), enforce single-use (`used_at`) + expiry, apply password-change core.
- Rate-limited per email + per IP.

### 5.3 Admin-forced reset
`company_admin` (own tenant) or `super_admin` calls `POST /users/{id}/reset-password` → sets `must_reset_password=true`, revokes sessions, optionally issues an invite/reset token via the Notifier. Audited.

### 5.4 New-user creation / invite
`POST /users` creates a user with `must_reset_password=true` and either a temporary password or an invite token; first login funnels into §5.1.

---

## 6. MFA design (TOTP built; WebAuthn scaffolded)

### 6.1 Enrollment
1. `POST /auth/mfa/enroll/start` (authenticated) → generate a TOTP secret, return an `otpauth://` provisioning URI (issuer "Velora") + secret for manual entry. Store the secret **encrypted at rest** (see §13.6) but keep `mfa_enabled=false` until proven.
2. `POST /auth/mfa/enroll/verify {code}` → validate a live TOTP; on success set `mfa_enabled=true`, `mfa_enrolled_at`, and return **one-time recovery codes** (shown once; stored **hashed** in `mfa_recovery_codes`).

### 6.2 Login challenge
When `mfa_enabled`, password success yields only an **MFA-pending token** (`typ=mfa`, ~5 min, authorizes only `/auth/mfa/verify`). `POST /auth/mfa/verify {code}` accepts a TOTP or a recovery code (recovery code is consumed). On success → full tokens with `amr:["pwd","otp"]`. The pending token can access no resources.

### 6.3 Management & step-up
- `POST /auth/mfa/disable` requires re-auth (password + current TOTP).
- **Step-up (scaffolded):** `amr` + `auth_time` in the access token let §3 mark specific high-risk actions (e.g. policy changes, bulk exports) as MFA-required-recent. Enforcement hooks are defined; wiring specific endpoints is a later milestone.
- **WebAuthn (scaffolded only):** the MFA service exposes a `method` abstraction (`totp` now, `webauthn` reserved) and the token `amr` model already accommodates it, so adding passkeys later doesn't reshape the login flow.

### 6.4 Anti-abuse
Rate-limit MFA attempts; lock after N failures; TOTP replay window kept tight (±1 step); recovery-code use is audited and single-use.

---

## 7. FastAPI project structure

Follows the existing repo convention: **Capitalized directories, lowercase file names** (matching `App/Core/config.py`, `App/Db/session.py`).

```
Backend/App/
  Main.py                     # app factory: middleware, exception handlers, router include, OpenAPI meta
  Api/
    Deps.py                   # get_current_principal, get_db (tenant session), require_permission, db_with_context
    V1/
      Router.py               # aggregates v1 routers under /api/v1
      Auth.py                 # /auth/*  (login, refresh, logout, password, mfa)
      Users.py                # /users/* (admin + /me)
      Health.py               # /health, /health/db
  Core/
    config.py                 # EXTEND: jwt keys/kid, ttls, cookie flags, mfa issuer, lockout thresholds, notifier cfg
    security.py               # EXISTING Argon2 (kept); may split password/jwt/mfa
    jwt.py                    # NEW: encode/decode, key management, alg pinning, kid rotation
    rbac.py                   # NEW: permission catalog + role→permission map + checks
    mfa.py                    # NEW: TOTP generate/verify, recovery codes, method abstraction
    context.py                # NEW: Principal + RequestContext dataclasses (the verified security identity)
    errors.py                 # NEW: typed AppError hierarchy + FastAPI handlers (uniform problem responses)
    ratelimit.py              # NEW: pluggable limiter (in-proc/Redis-ready) for login/mfa/reset
  Services/
    auth_service.py           # login, refresh+rotate, logout, password flows, mfa orchestration
    user_service.py           # create/list/update/deactivate, admin reset
    audit_service.py          # append-only writes to audit_logs / access_audit (single writer)
    notifier.py               # NEW: Notifier interface + LoggingNotifier (email/SMS later)
  Schemas/
    auth.py, user.py, common.py   # Pydantic request/response DTOs (boundary contracts)
  Db/                          # EXISTING (M1) — models, session, base; session gets a request-scoped helper
```

`Db/session.py` gains a request-scoped dependency variant (open → `SET LOCAL` from Principal → yield → commit/rollback/close). The existing `tenant_session` context manager stays for scripts/tests.

---

## 8. API endpoints (v1)

All under `/api/v1`. `A` = anonymous, `R` = reset-token, `M` = mfa-pending-token, `✓` = full access token.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/auth/login` | A | Password auth → tokens / `mfa_required` / `password_reset_required` |
| POST | `/auth/mfa/verify` | M | Submit TOTP/recovery → full tokens |
| POST | `/auth/refresh` | cookie | Rotate refresh, issue new access |
| POST | `/auth/logout` | ✓ | Revoke current refresh family |
| POST | `/auth/logout-all` | ✓ | Revoke all user sessions (bump token_version) |
| POST | `/auth/password/change` | ✓ or R | Change own password (also completes forced reset) |
| POST | `/auth/password/forgot` | A | Begin self-service reset (always 200) |
| POST | `/auth/password/reset` | A(token) | Complete self-service reset |
| POST | `/auth/mfa/enroll/start` | ✓ | Get TOTP secret / otpauth URI |
| POST | `/auth/mfa/enroll/verify` | ✓ | Activate MFA, return recovery codes |
| POST | `/auth/mfa/disable` | ✓ | Disable MFA (re-auth required) |
| GET | `/auth/me` | ✓ | Current principal (id, company, role, perms, mfa state) |
| POST | `/users` | ✓ `user:manage` | Create/invite user (tenant-scoped) |
| GET | `/users` | ✓ `user:read` | List users (RLS tenant-scoped) |
| GET | `/users/{id}` | ✓ `user:read` | Get one |
| PATCH | `/users/{id}` | ✓ `user:manage` | Update role / is_active |
| POST | `/users/{id}/reset-password` | ✓ `user:manage` | Admin-forced reset |
| POST | `/users/{id}/deactivate` | ✓ `user:manage` | Disable + revoke sessions |
| GET | `/health` | A | Liveness |
| GET | `/health/db` | A | Readiness (DB round-trip) |

Every state-changing auth/user event writes an append-only audit row via `audit_service`.

---

## 9. PostgreSQL RLS session integration

This is where M2 meets the M1 guarantee. The rule: **`SET LOCAL` values come only from a verified `Principal`.**

### 9.1 Request-scoped session dependency
`Deps.get_db` (and the context-bearing `db_with_context(access_context=...)` variant used by compliance/bias routes):
1. `get_current_principal` verifies the access token → `Principal(user_id, company_id, role, perms, is_super_admin, amr, token_version)`.
2. Open a `velora_app` session, `BEGIN`.
3. Emit `SET LOCAL` (via the M1 `set_config(..., true)` calls) for:
   - `app.current_company_id` = `principal.company_id` (or target company for an audited super_admin op),
   - `app.is_super_admin` = `principal.is_super_admin`,
   - `app.access_context` = the route's declared context **iff** the principal holds `monitor:read`, else empty,
   - `app.auth_lookup` = false for all resource traffic.
4. `yield` session to the service; `COMMIT` on success, `ROLLBACK` on exception, always `close`.

Because `SET LOCAL` is transaction-scoped and reset on COMMIT/ROLLBACK (M1 property), context cannot leak between pooled connections/requests.

### 9.2 Special pre-tenant contexts
- **Login / forgot / reset lookups:** `auth_lookup=true`, no company → confined to the `users` (and `password_reset_tokens`) SELECT exceptions.
- **Refresh lookups:** `auth_lookup=true` → new `refresh_tokens` SELECT exception, by-hash only.
- **token_version check:** on access-token verify, if the token's `tv` < the user's current `token_version`, reject (forces re-login). This read also uses the narrow auth-lookup path or is cached; see §11.

### 9.3 Invariant tests
Automated tests assert that a request authenticated for tenant A cannot read tenant B, and that no code path sets `access_context`/`is_super_admin` from client-supplied data.

---

## 10. Database / schema changes (new Alembic migration `0005_auth`)

**New tables (all RLS-enabled; `velora_app` granted DML; append-only where noted):**

1. **`refresh_tokens`** — `id, user_id FK, company_id (nullable, same super_admin CHECK pattern as users), token_hash UNIQUE, family_id, issued_at, expires_at, revoked_at, replaced_by_id, user_agent, ip`. RLS: tenant policy + **narrow `auth_lookup` SELECT exception** (by-hash resolution before tenant context).
2. **`password_reset_tokens`** — `id, user_id, company_id, token_hash UNIQUE, purpose, created_at, expires_at, used_at`. Single-use; same auth-lookup SELECT exception.
3. **`mfa_recovery_codes`** — `id, user_id, company_id, code_hash, used_at`. Plain tenant-scoped (user identity known during MFA verify via the pending token).

**`users` column additions:**
- `failed_login_count int not null default 0`
- `locked_until timestamptz null`
- `mfa_enrolled_at timestamptz null`
- `token_version int not null default 0` (global-revocation counter, §11)

**Data hygiene (recommended, §13.5):** normalize email — move to `citext` or add a functional unique index on `lower(email)` so uniqueness is case-insensitive.

**Grants & policies:** the migration grants `velora_app` DML on the new tables and creates their RLS policies + the two auth-lookup SELECT exceptions, following the exact patterns in `0003_rls_and_triggers.py` (including `FORCE ROW LEVEL SECURITY`). No new PG enum members are required — auth events reuse `AuditAction.LOGIN`/`ACCESS` with a detail payload, avoiding enum churn. (If we prefer explicit `logout`/`mfa` audit actions, that's a small additive enum migration — **Decision point C.**)

`mfa_secret` (already on `users`) becomes an **encrypted** value (§13.6) rather than plaintext.

---

## 11. Security considerations

- **Password storage:** Argon2id (M1), with transparent rehash-on-login via existing `needs_rehash`. Enforce strength + a small password-history check to block immediate reuse.
- **User enumeration:** constant-shape responses + dummy-hash verify on unknown email; `forgot` always returns 200.
- **Brute force:** per-account lockout with backoff (`failed_login_count`/`locked_until`) + IP/email rate limiting on login, MFA, reset.
- **JWT:** short TTL, pinned algorithm (no `alg:none`/confusion), `iss`/`aud` validation, `typ` separation so a reset/mfa/refresh token can't be replayed as an access token, `kid` rotation.
- **Instant revocation:** `token_version` on the user; bumped on password change, role change, deactivate, logout-all. Access tokens carrying a stale `tv` are rejected before their 15-min expiry — closing the classic stateless-JWT revocation gap.
- **Refresh theft detection:** rotation + family revocation on reuse (§4.2).
- **Cookies:** `httpOnly`, `Secure`, `SameSite=Strict`, path-scoped; CSRF double-submit for cookie flows.
- **The RLS invariant:** `is_super_admin` and `access_context` are derived server-side from the verified principal + route only. This is the line that keeps M1's guarantee real; it is tested explicitly.
- **Secrets:** JWT signing key(s) and MFA/encryption keys come from env/secret store, distinct from DB creds, never in the repo. Support key rotation.
- **MFA at rest:** `mfa_secret` encrypted; recovery codes hashed + single-use.
- **Transport:** TLS assumed at the edge; app emits HSTS + standard security headers (`X-Content-Type-Options`, `X-Frame-Options`/CSP, `Referrer-Policy`).
- **Audit/PII:** never log tokens, passwords, TOTP secrets, or recovery codes. Auth events land in append-only `audit_logs`; monitor-attribute reads land in `access_audit` (M1 tables).
- **Timing/DoS:** Argon2 cost is deliberate; login rate-limiting prevents hash-flooding.

---

## 12. Testing strategy

Real-Postgres integration tests remain the primary gate (M1 established this; suite skips cleanly with no DB). Security-invariant tests are treated as release blockers.

**Unit**
- Password hash/verify/rehash; strength/history rules.
- JWT encode/decode: tamper, expiry, `nbf`, wrong `aud`/`iss`, alg-confusion, `typ` misuse, `kid` selection.
- TOTP generate/verify (drift window, replay); recovery-code hashing/consumption.
- RBAC map: full role×permission matrix.

**Integration (Postgres)**
- Login: happy path, wrong password, inactive, locked, enumeration timing/shape parity.
- Forced-reset flow; reset token single-use + expiry; forgot always-200.
- Refresh rotation; **reuse detection revokes the family**.
- MFA: enroll→verify→activate; login requires MFA when enabled; pending token can access no resources; recovery-code login consumes the code.
- `token_version` bump invalidates outstanding access tokens.

**Security invariants (blockers)**
- Tenant A token cannot read tenant B (driven through `Deps` so `SET LOCAL` is exercised).
- `auth_lookup` context can only SELECT `users`/token tables — not other tenant tables, and cannot UPDATE.
- `employee` role cannot reach `employee_monitor_attributes`; `compliance_officer` on a designated route can, and the read writes an `access_audit` row.
- No route sets `access_context`/`is_super_admin` from client input (covered by targeted tests + a review checklist).
- Ownership: `employee` can read only their own records.

**Contract**
- Snapshot of access-token claim shape (the contract M4/M5/M7 will depend on).
- OpenAPI schema generated and checked into review.

Target: extend the M1 8-gate suite; auth adds ~20–30 focused cases. CI runs migrations to head then pytest, exactly like M1.

---

## 13. Recommended architectural improvements (and why)

1. **Asymmetric JWT signing + JWKS (EdDSA/RS256), `kid` rotation.** Lets the ML service and future services verify tokens without the signing secret; enables rotation without downtime. *Why now:* the token contract is set in M2 and consumed in M5 — cheap now, expensive to retrofit. *(Decision point A.)*
2. **DB-backed rotating refresh tokens with reuse detection** instead of stateless refresh. Gives revocation, session management, and breach detection — table stakes for a finance/PII platform.
3. **Single security choke-point (`Deps.py`) that both authorizes and sets RLS GUCs** from one verified `Principal`. Makes it structurally impossible for authz and tenancy to disagree.
4. **Permission-based RBAC** (catalog + map) rather than role strings sprinkled through routes. Auditable, testable as a matrix, extensible to custom roles.
5. **Case-insensitive email** (`citext` / functional unique index) + always-verify anti-enumeration. Correctness *and* a common security gap closed together.
6. **Encrypt `mfa_secret`; hash recovery codes.** Defense in depth appropriate to the sensitivity of this data set; envelope key from a secret store.
7. **Pluggable `Notifier` interface** (email/SMS) with a logging implementation now. Unblocks reset/MFA flows and keeps them fully testable before a provider is chosen.
8. **Single append-only audit writer (`audit_service`) with request-id correlation.** One place guarantees auth events are recorded consistently for compliance.
9. **`token_version` global-revocation counter.** Instant logout-all / post-role-change invalidation without waiting out access-token TTL — removes the main stateless-JWT weakness.
10. **App-layer rate limiter/lockout abstraction now (Redis-ready).** Real protection in M2; swap the backend at the gateway later without touching call sites.
11. **Split `security.py` into `password` / `jwt` / `mfa`** as it grows, keeping each primitive independently testable and dependency-light (preserving the M1 property that the seed migration can import password hashing without the ORM).

---

## Decision points needing your sign-off

- **A. JWT signing:** asymmetric EdDSA/RS256 from day one (recommended), or start HS256 behind the same interface and migrate later?
- **B. Token transport:** refresh-in-httpOnly-cookie + access-in-body (recommended for the Next.js M7 SPA), or bearer-only for a pure API-token model?
- **C. Audit granularity:** reuse `AuditAction.LOGIN`/`ACCESS` with a detail payload (no enum migration), or add explicit `logout`/`mfa`/`password_reset` enum members?

Once you confirm these three (and the design overall), I'll produce the **file-by-file implementation plan** for your approval per our standing rule, then build M2.
