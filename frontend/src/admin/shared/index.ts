/* ============================================================================
   `admin/shared/` PUBLIC API — the admin portal's boundary infrastructure.

   Portal-agnostic infrastructure (API client, server-state cache, auth/session
   boundary, theme) now lives in the project-wide `@/shared` layer; import those
   from there. What remains here is admin-SPECIFIC: the admin shell + chrome, the
   admin RBAC gate, the admin information architecture, and presentational
   helpers shared across admin pages.

   This barrel is the ONLY surface other modules and the route layer may import
   from admin `shared`. Everything not re-exported here is internal (e.g. the
   shell's ErrorBoundary and full-page Loading primitives are used only within
   `shared` via relative imports). No feature-domain concepts belong here.
   ========================================================================== */

// Notifications
export { ToastProvider, useToast } from "./components/Toast";

// Shell + RBAC boundary (the shell's own ErrorBoundary and full-page loading
// primitives stay internal — imported relatively within shared, not exported)
export { AppShell } from "./components/AppShell";
export { RequireSuperAdmin } from "./components/RequireSuperAdmin";

// Presentational page header shared by structurally-identical in-shell pages
export { PageHeader } from "./components/PageHeader";

// Presentational KPI tile for the overview dashboard (module summaries fill it)
export { SummaryTile } from "./components/SummaryTile";
export type { SummaryTone } from "./components/SummaryTile";

// Information architecture (single source of truth for sidebar + home quick-nav)
export { ADMIN_NAV } from "./nav";
export type { AdminNavItem } from "./nav";

// Display helper: humanize raw backend identifiers (metric / alert keys)
export { humanizeKey } from "./format";
