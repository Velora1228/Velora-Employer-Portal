# Velora — working playbook (read this first)

Employer-sponsored salary-advance platform. This file is the shared operating
contract for **everyone working in this repo, including Claude Code**. If you are
an AI agent: follow these rules exactly; they override your defaults.

## Repo layout
- `frontend/` — Next.js 16 (App Router) · React 19 · TypeScript · **CSS Modules + OKLCH design tokens** (`src/styles/tokens.css`). **No Tailwind.**
- `Backend/` — FastAPI · Postgres 16 · SQLAlchemy · Alembic · multi-tenant via **Postgres RLS** · RBAC. Real and substantial (auth+MFA, RLS isolation, ML scoring, outcome loop, 62 tests).
- Three surfaces, ONE Next app, ONE backend, ONE auth (role-based post-login routing):
  - **Admin console** — `src/admin/*` + routes `src/app/admin/**`. `SUPER_ADMIN` only. Own origin in prod.
  - **Employer portal** — `src/components/*` + routes `src/app/(employer)/**`. Tenant roles.
  - **Employee portal** — `src/app/employee/**` (branch `feat/employee-portal-mvp`, unmerged).

## Ownership split (who touches what)
- **Krsna → Admin console** (`src/admin/**`, `src/app/admin/**`) **+ steward of `src/shared/**`, `src/components/ui/**`, `tokens.css`, auth.**
- **Teammate → Employer + Employee portals** (`src/components/**` except `ui`, `src/app/(employer)/**`, `src/app/employee/**`).
- **Neither owns the shared layer unilaterally.** Any change to `src/shared/**`, `src/components/ui/**`, `src/styles/tokens.css`, or the auth provider is a **separate small PR, reviewed by both, merged to `main` first**, before feature work builds on it.
- **Backend** changes: coordinate in the PR description; flag any new/changed endpoint so the other portal isn't surprised.

## Git rules (non-negotiable)
- **Never commit to `main` directly.** One branch **per slice** (`feat/<portal>-<slice>`), open a PR, get a **Vercel preview**, review, then merge.
- Keep slices **small** and merge to `main` **often** — two long-lived branches editing shared files is the main way this goes wrong.
- Set a real local git identity in each clone (`git config user.name/user.email`) so history attributes correctly.
- Rebase onto `main` before opening a PR.

## Architecture conventions
- **Boundaries are lint-enforced** (`eslint-plugin-boundaries`): `feature → shared` only; **never `feature → feature`**; `shared` imports nothing from a portal; **barrel-only imports** (`@/shared`, `@/admin/shared`, never deep paths). Do not weaken these.
- `src/shared/**` = portal-agnostic infra ONLY (api client, TanStack Query provider, `AuthProvider`/`SessionUser`, theme, health). Its `index.ts` barrel is the entire public surface.
- **Module-per-domain** (admin): `src/admin/<domain>/{api.ts, components/, index.ts}`. Employer uses the established `src/components/<section>/` layout.
- **Data seam**: a thin provider + **per-surface data hooks** (TanStack Query, module-owned query keys) are the single mock→API swap point. Server state = TanStack Query; global state only for true app concerns; URL for view state.
- **View-model rule**: NO wire→view mapping layer by default. Add a `viewmodel.ts` only when a surface needs a *real* transform (multiple renames, computed fields, redaction, type changes). Never fabricate data with no backend source — render honest empty/"Not yet observed" states.
- **Design**: everything flows through the OKLCH tokens in `tokens.css` (brand mineral-teal, hue ~208). Meaning never by color alone — status always pairs with icon/shape/label. Design both light and dark.

## Verification standard (adversarial — required before "done" or commit)
Assume the implementation is WRONG until you have actively proven it correct. Never
stop after one successful interaction; never mark something verified if exercised once.
- Use **Playwright** (installed: v1.61 + Chromium) to drive the app as a real user.
- Cover: every clickable (classify Works / Placeholder-by-design / Broken); **state transitions** (after pagination, search, filter, select, dialog open/close, edit, cancel, refresh, logout→login); **search matrix** (first/middle/last/nonexistent/partial/exact/case/whitespace/clear — not just page one); **pagination matrix**; **responsive** widths 1280/1440/1512/1728/1920 (tooltips, popovers, sticky, overflow, clipping incl. vertical); **network correlation** (right request, right params, right render, failure UI); **error paths** (500s, empty, delays, expired session, logout, refresh).
- **After every fix, re-run the ENTIRE suite** and hunt regressions from the fix. Not complete until a full pass finds **zero new defects**.
- Before declaring VERIFIED, answer: what did I try to break? what unexpectedly failed? which prior assumptions were wrong? what's still unverified? confidence + why?
- **Commit policy**: don't commit until every criterion is tested multiple ways, all regressions fixed, no clickable unclassified, and you've actively tried to falsify your own work.

## Commands
Frontend (from `frontend/`):
- `npm run typecheck` · `npm run lint` (scope = admin + shared; employer/employee not yet in lint scope) · `npm run build` — all must exit 0.
- Dev server: `npm run dev` → http://localhost:3000
Backend (from `Backend/`, venv active):
- `uvicorn App.Main:app --reload` → http://localhost:8000 · migrations via `alembic upgrade head`.
- `pytest` for the backend suite.

## Local env + test accounts (dev DB)
- Postgres 16 local; backend `.env` sets DB URLs, `VELORA_CORS_ALLOW_ORIGINS=["http://localhost:3000"]`, `VELORA_REFRESH_COOKIE_SECURE=false`. Frontend `.env.local`: `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1`.
- **Super admin** → `/admin/login` · `admin@velora.dev` / `Test1234!`
- **Company admin (employer)** → `/login` · `admin@northwind.dev` / `Test1234!`
- Seeded: 1 company (Northwind Traders), 32 employees (NW-0001..0032). A super_admin is refused the employer portal and vice-versa (by design).

## Roadmap
- **F1** Employer Roster (F1a reads done) · **F2** Requests/Pipeline · **F3** Advances & Repayments · **F4** Portfolio & Dashboard · **F5** Policy · **F6** Audit & Analytics — each migrates one employer surface off `fixtures.ts` onto the real backend.
- Admin: wired through Slice 3c + integration S0. Employee: MVP built, unmerged, backend gaps (Documents/Notifications have no backend; employee repayment-read permission missing).
- See `docs/admin/Architecture.md` for the admin design in depth.
