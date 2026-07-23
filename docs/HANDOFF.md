# Velora — Integration Handoff (2026-07-23)

Snapshot at the `feat/admin-portal → main` integration (PR #1). See `CLAUDE.md` for the standing playbook.

## Complete
- **Integration PR #1** opens `main` to 22 verified commits: shared infra (`src/shared/*`), admin console (Companies + Users + safety invariants), employer auth + F1a Roster (live reads). Fast-forwardable, **no conflicts**.
- **Verified:** backend suite **278 passed**; frontend `tsc`/`lint`/`build` exit 0; admin adversarial QA **22/22, 0 console errors**; employer roster **28/28**; all routes 200.
- **`CLAUDE.md`** shared playbook committed.

## Remaining
- **Admin MVP (~65%):** change-role · Slice 4 Ops+ML oversight (backend ready) · Slice 5 Overview dashboard.
- **Employer:** F2 Requests/Pipeline → F6 Audit (F1a reads done).
- **Employee:** MVP unmerged; backend gaps (Documents & Notifications have no backend; employee repayment-read permission missing).

## Known technical debt
- **Tests wipe the target DB** (`conftest _clean` TRUNCATEs) — run `pytest` against a **disposable** `VELORA_DATABASE_URL`, never the dev DB.
- **`update_user` demotion of a super → 500** (no `company_id` in the update contract + append-only audit + `ck_users_non_super_admin_has_company`). Owned by the change-role slice (extend contract + handle it).
- Role changes audit as generic `user_updated` (no old→new); add a specific event with change-role.
- **Employee branch predates the `src/shared` lift** (uses no `@/shared`) — adopt the shared layer when wiring it to the backend.
- Companies can't be hard-deleted once they have audit events (append-only trail) — **by design**.

## Recommended branching strategy (parallel dev)
- **`main` = integration point** (PR #1). Branch **per slice** off `main`: `feat/<portal>-<slice>`. PR + Vercel preview, small, merge often; rebase before PR.
- **Ownership:** Krsna → admin + steward of `src/shared`/`ui`/`tokens`/auth. Teammate → employer + employee.
- **Shared-layer changes** (`src/shared/**`, `src/components/ui/**`, `tokens.css`, auth) = their **own small PR, reviewed by both, merged first** — never bundled in a feature PR.
- **Employee merge = guided re-integration**, not blind: after PR #1 lands, resolve the 2 overlapping layout files (`src/app/layout.tsx`, `src/app/(employer)/layout.tsx`) and unify the `(employer)` route group to `main`'s canonical structure; employee-specific paths (`src/components/employee/*`, `src/app/employee/*`) merge clean. Do it jointly, then adversarial-QA.
