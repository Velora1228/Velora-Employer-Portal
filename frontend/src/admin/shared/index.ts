/* ============================================================================
   `shared/` PUBLIC API — the admin portal's boundary infrastructure.

   This barrel is the ONLY surface other modules and the route layer may import
   from `shared`. Everything not re-exported here is internal to shared. Keep
   this list domain-agnostic (auth, API client, server-state cache, shell,
   notifications, IA) and, importantly, keep it to what actually crosses the
   boundary: shell/guard internals (ErrorBoundary, the full-page loading/message
   primitives) are used only within `shared` via relative imports and are NOT
   re-exported — they are implementation details, not public API. No
   feature-domain concepts belong here.
   ========================================================================== */

// Server-state cache
export { AdminQueryProvider } from "./api/query";

// API client (feature modules build their api/ layer on this)
export { apiFetch, ApiError } from "./api/client";
export type { RequestOptions } from "./api/client";

// Auth / session
export { AuthProvider, useAuth } from "./auth/AuthProvider";
export type { AdminUser, AuthStatus, LoginOutcome } from "./auth/types";

// Notifications
export { ToastProvider, useToast } from "./components/Toast";

// Shell + RBAC boundary (the shell's own ErrorBoundary and full-page loading
// primitives stay internal — imported relatively within shared, not exported)
export { AppShell } from "./components/AppShell";
export { RequireSuperAdmin } from "./components/RequireSuperAdmin";

// Presentational page header shared by structurally-identical in-shell pages
export { PageHeader } from "./components/PageHeader";

// App-level system health (not owned by any feature module)
export { useHealth } from "./health/useHealth";
export type { HealthState } from "./health/useHealth";

// Information architecture (single source of truth for sidebar + home quick-nav)
export { ADMIN_NAV } from "./nav";
export type { AdminNavItem } from "./nav";
