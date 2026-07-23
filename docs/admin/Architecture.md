# Admin Portal — Architecture

The Velora Admin Portal is Velora's **internal operations console** (super-admin
only) — a separate surface from the employer and employee portals. It is **fully
wired to the FastAPI backend**, never mock data: a company created here is real.

This document records the architectural decisions we committed to before writing
code, so future contributors extend the portal without eroding them.

---

## 1. Module boundaries (vertical feature modules)

Code is organized by **domain module**, not by technical layer, mirroring the
backend's domain slicing (`Companies` API ↔ `company_service` ↔ `companies/`).

```
src/admin/
  shared/        boundary infrastructure (see §2)
  companies/     a feature module: api · routes · components · view-models · types
  users/         (future)
  operations/    (future)
  ml/            (future)
  compliance/    (future)
  (billing/, support/, settings/ — reserved; not scaffolded until backed)
src/app/admin/   the route layer (composition root)
```

**Dependency direction (enforced):**

- a feature module may import **only `shared`** (and its own internals);
- a feature module may **never** import another feature module;
- `shared` may **never** import a feature module;
- the route layer (`src/app/admin`) is the composition root and may import anything.

When one module genuinely needs another's data (e.g. a company's users), compose
at the **route/page level** or consume the other module's **public barrel** —
never reach into its internals.

## 2. The `shared/` admission rule

`shared/` holds **boundary infrastructure and domain-agnostic primitives only**:
auth/session, the API client, the query cache, the shell, notifications, generic
loading/error primitives, the nav (IA). Something earns a place in `shared/` only
if it is (a) needed by ≥2 modules **and** (b) domain-agnostic.

**Domain logic never goes in `shared/`, even if two modules need it.** Instead one
module owns it and exposes a narrow public interface. This prevents `shared/` from
becoming the dumping ground the module structure exists to avoid.

## 3. Barrel-only imports (the public contract)

Each module has a single public entry — its `index.ts` **barrel**. Cross-module
imports go through the barrel (`@/admin/companies`); internal files use relative
paths. Anything not re-exported from the barrel is **unreachable from outside** —
so internal-ness is automatic and no `internal/` folder is required. The barrel
*is* the module's contract.

## 4. Architectural enforcement (CI)

Boundaries are **mechanically enforced**, not left to discipline
(`frontend/eslint.config.mjs`, `eslint-plugin-boundaries` v7):

- `boundaries/dependencies` — the dependency-direction rules in §1. Requires
  `import/resolver: typescript` so the `@/` path alias resolves to real files;
  **without alias resolution the rules silently no-op.**
- `no-restricted-imports` — bans deep imports (`@/admin/<module>/<anything>`),
  enforcing the barrel-only contract in §3.

Run with `npm run lint` (CI uses `--max-warnings 0`). The rule set is deliberately
small; new CI rules must be mechanical (no false positives) — anything requiring
human judgement belongs in code review, not CI. Legitimate exceptions use a
visible, reviewed inline override, never a global disable.

## 5. State ownership

Three scopes, kept strictly separate — the failure mode we avoid is a large global
store that becomes implicit coupling.

- **Server state → the query cache** (TanStack Query). Never mirror server data
  into a global client store. See §6.
- **Feature UI state → local** (component state, or a module-scoped store for
  state shared across one module's components). Never global for intra-module needs.
- **Global state → true application concerns only** — auth/session, tenant/target
  context, shell/layout, preferences. It passes the same domain-agnostic bar as
  `shared/`. Promote feature state to global only by an **ownership** test (needed
  by ≥2 modules or the shell, owned by no single domain, conceptually app-level),
  never for convenience. Such promotions should be rare.
- **View state (filters, selected id, pagination, tab) → the URL** first — it is
  deep-linkable, bookmarkable, survives refresh, and couples nothing.

## 6. Server-state / query ownership

The **QueryClient is shared infrastructure**; each feature module owns its **query
keys and hooks** in its own `api/` layer and exposes them through its barrel. So
the cache is shared but its entries are module-scoped — no module reads another's
keys. Defaults live in one place (`shared/api/query.tsx`): 30s stale time, no
retry on 401/403/404.

## 7. The API client (single seam)

All backend traffic goes through `shared/api/client.ts`, which carries the
cross-cutting context every call needs:

- **Auth** — the in-memory super-admin access token. The refresh token is an
  httpOnly cookie; the access token is never in localStorage. `credentials:
  "include"` so the cookie rides along.
- **Request scoping is NOT carried by the client via headers.** The backend
  derives the caller's identity and tenant scope from the **signed JWT claims**
  (a super-admin is platform-wide via the `is_super` claim), and where a specific
  tenant is targeted it travels in the request **payload** (e.g. `company_id`),
  authorized by that claim — never from a header (`Api/Deps.py`: scope comes from
  "the token's signed claims — never from request bodies, query params, or
  headers"). Audit actor identity is likewise derived from the JWT, so every
  audited mutation is attributed correctly just by carrying the access token.
- **Errors** — normalized to `ApiError { status, message, payload }`.

## 8. Shell responsibilities (thick boundaries, thin ergonomics)

The shell owns, from day one, the pieces that are security-critical or painful to
retrofit — **thick**:

- super-admin authentication (`AuthProvider`)
- the RBAC route guard (`RequireSuperAdmin`, gating the whole `/admin` tree on the
  backend's `me.is_super_admin`)
- tenant/audit context (the API client)
- the server-state cache provider
- layout + navigation

Ergonomic layers are **thin** and evolve by extraction, not prediction:
notifications (a minimal toast), error presentation, and loading patterns start
minimal and are generalized from the first real module (Companies) — not designed
up front.

## 9. The operational home (composition surface)

`/admin` is a lightweight operational home that ships early and grows as modules
expose **summary** components. Composition is **static**: each module's summary is
a plain import from its public barrel (e.g. `import { CompaniesSummary } from
"@/admin/companies"`) — **no runtime registry** (we don't need plugin
extensibility). The home owns no domain logic; it composes app-level tiles plus
module summaries. A richer executive/analytics view is a later, separate decision.

## 10. Build order (vertical slices)

Each slice is a thin end-to-end cut that leaves the app deployable; risk is
front-loaded into the smallest scopes.

- **Slice 0** — shell + auth + operational home + enforced boundaries. *(done)*
- **Slice 1** — Companies **read** (adds `GET /companies`, the first cross-tenant
  read; establishes the module template). Read-only; pause before mutations.
- **Slice 2** — Companies onboarding **write + invite** (first audited cross-tenant
  mutation; delivers real company onboarding).
- **Slice 3** — Users (validates the template + first cross-module composition).
- **Slice 4** — Operations & ML Platform.
- **Slice 5** — Overview executive-dashboard decision.

Deferred (no backend yet): Support, Billing, platform Settings/feature-flags.

---

## 11. Cross-portal shared foundations

Some primitives are genuinely **platform-wide** — used by the Employer, Employee,
and Admin portals alike (e.g. the theme controller, the API client, the
auth/session boundary, the RBAC permission types that mirror the backend).

**End state:** a top-level `src/shared/` layer for cross-portal primitives, with
the same admission rule as `admin/shared` — **cross-portal AND domain-agnostic
only.** No portal owns another portal's shared code.

**Status (S1.2, done):** `src/shared/` now exists and hosts the infrastructure
lifted out of `admin/shared`: the API client (`api/client`), the TanStack Query
provider (`api/query`), the auth/session boundary (`auth/AuthProvider` + auth
DTOs), and the theme primitive (`theme/useThemeController`). The admin portal
consumes them through the `@/shared` barrel. A backend system-health probe
(`health/useHealth`) also lives here. Dependency direction is **lint-enforced**:
`project-shared → project-shared` only — it may never import a portal, which
statically forbids a cycle (see `eslint.config.mjs`; verified by a negative
probe during S1.2).

**Not yet moved (deliberately):** the theme primitive's remaining duplicates are
NOT consolidated, because doing so touches those portals (out of scope for a pure
infra lift): the employer portal's inline theme state in
`src/components/providers/PortalProvider.tsx`, and the unmerged Employee Portal
branch's `src/lib/useThemeController.ts`. The single canonical copy now lives at
`src/shared/theme/useThemeController.ts`; the duplicates adopt it when each
portal's auth/theme wiring is next touched (employer = S1.3). Until then they are
kept in sync **by contract, not by tooling** — no synchronization machinery is
warranted for a small, stable duplication.

### 11.1 The theme behavioral contract (authoritative)

The copies are disposable implementations of this contract; **the contract is the
source of truth, not the code**. Both copies (and the root-layout pre-paint
script) must honor exactly:

- **localStorage key:** `velora-theme`
- **Allowed stored values:** `light`, `dark`, `system`
- **Applied attribute:** `data-theme` on `<html>`, resolved to `light` or `dark`
  (never `system` — `system` resolves against `prefers-color-scheme`)
- **Pre-paint resolution:** the root layout resolves and applies `data-theme`
  before first paint, so no portal flashes the wrong theme on load; the hook then
  keeps it in sync.

Because both portals share one browser `localStorage`, gross contract violations
(e.g. a renamed key or attribute) tend to surface quickly as visibly broken
cross-portal theming. **Do not over-rely on this**, however: subtler divergences —
initialization/pre-paint timing, `system`-theme resolution, or `prefers-color-scheme`
listener behavior — can differ without any obvious signal. The freeze rule below,
not visibility, is the actual guarantee.

### 11.2 Adoption Trigger

The canonical implementation now lives at `src/shared/theme/useThemeController.ts`.
Any *functional* change to theme behavior must be made **there, and only there**.

The remaining duplicates (employer inline theme, unmerged employee `src/lib` copy)
adopt the canonical primitive when each portal's auth/theme wiring is next touched
(employer = S1.3) — re-point the portal at `@/shared` and delete its copy. Do
**not** modify a duplicate to add behavior; needing such an edit is the signal to
finish that portal's adoption, not to fork further.

Until a duplicate is adopted, it is **frozen**: treat it as a read-only snapshot
of the contract above.
