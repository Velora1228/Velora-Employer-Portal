# Velora M3 — Employee & Employment Data (as built)

**Status:** IMPLEMENTED. Depends on M1 (schema/RLS) + M2 (auth/RBAC/API).
**Goal:** the complete, ingestible, queryable employee-data surface the M4
recommendation engine will read — done right *before* a decision engine consumes
it, because bad employee data silently corrupts every downstream recommendation.

## Scope
**Owns (write):** employee lifecycle, employment-history events, synchronous CSV
ingestion, the shared validation core, and the query/profile surface.
**Reads only:** the aggregated profile stitches in financial obligations, consent,
and history but never writes them (those belong to M4+). `employee_monitor_attributes`
(protected characteristics) stays on its M1 compliance-only quarantine — the
employee path never reads or writes it (invariant test enforces this).

## Key decisions (approved)
1. **Employee + employment core only** — financial obligations/consent are
   read-only in the profile; their write paths land with the milestone that
   creates them.
2. **Synchronous, size-capped CSV** (`MAX_ROWS=5000`, 5 MiB) behind a plain
   function, so a background worker can replace it later with no API change.
3. **`employee_status` enum** (`active/inactive/archived`) — soft lifecycle;
   employees are never hard-deleted (FK-referenced by requests/recommendations;
   audit integrity depends on their survival).

## Architecture improvements folded in
- **Business-key uniqueness** `UNIQUE (company_id, employee_external_id)` — the
  M1 gap that makes CSV upsert idempotent (migration 0006).
- **Keyset (cursor) pagination** on `(created_at, id)` via a Postgres row-value
  comparison + a covering index — scales without offset skew/skips.
- **One validation core** (`Services/employee_validation`) shared by the API and
  CSV paths so they cannot diverge; `collect()` never raises (per-row CSV
  reporting), `validate_or_raise()` wraps it for the API (422 + field details).
- **Savepoints** around constraint-sensitive inserts so a duplicate unwinds only
  that row, leaving the request transaction usable.
- **CSV = validate-all-then-apply, atomically** — any invalid row rejects the
  whole upload with a precise per-row report; re-upload is idempotent (upsert).

## Database (migration 0006)
`employee_status` enum (idempotent create; also in `PG_ENUMS`), `employees.status`
column (default `active`), `UNIQUE (company_id, employee_external_id)`, and filter
indexes `(company_id, status)`, `(company_id, department)`, `(company_id, created_at, id)`.
No RLS changes — M1 tenant policy already covers `employees`. Round-trips.

## RBAC (no migration — string constants)
`employee:read / :write / :import / :manage`. hr_manager → read+write+import;
company_admin → +manage; finance_officer & compliance_officer → read;
the bare `employee` role → read, **narrowed to its own record** in the service
via the M2 `employee_id` token claim (ownership; RLS is only company-level).

## API (`/api/v1/employees`)
`POST` · `GET` (filter+keyset page) · `GET /{id}` · `PATCH /{id}` ·
`POST /{id}/deactivate` · `POST /{id}/archive` · `GET /{id}/profile` (aggregated) ·
`GET /{id}/history` · `POST /{id}/history` · `POST /import` (multipart CSV).

## Testing (32 new; 95 total, all green)
Unit: validation core, RBAC additions. Integration: CRUD+lifecycle, CSV
(idempotent upsert / atomic reject / unknown-column / in-file dup / permission),
search+filter+keyset pagination. **Security invariants (blockers):** tenant
isolation on employees, employee-sees-only-own (list/get/profile), the monitor
quarantine staying shut on the profile path, and employee-cannot-write.
