/* ============================================================================
   `shared/` PUBLIC API — the admin portal's boundary infrastructure.

   This barrel is the ONLY surface other modules and the route layer may import
   from `shared`. Everything not re-exported here is internal to shared. Keep
   this list domain-agnostic: auth, tenant/audit-carrying API client, server-
   state cache, shell, notifications, generic loading/error primitives. No
   feature-domain concepts belong here.
   ========================================================================== */

// Server-state cache
export { AdminQueryProvider, makeQueryClient } from "./api/query";

// API client (feature modules build their api/ layer on this)
export { apiFetch, ApiError, setTargetCompany } from "./api/client";
export type { RequestOptions } from "./api/client";

// Auth / session
export { AuthProvider, useAuth } from "./auth/AuthProvider";
export type { AdminUser, AuthStatus, LoginOutcome } from "./auth/types";

// Notifications
export { ToastProvider, useToast } from "./components/Toast";

// Shell + RBAC boundary
export { AppShell } from "./components/AppShell";
export { RequireSuperAdmin } from "./components/RequireSuperAdmin";
export { ErrorBoundary } from "./components/ErrorBoundary";

// Generic loading/error primitives
export {
  FullPageSpinner,
  FullPageMessage,
  SkeletonBlock,
} from "./components/Loading";

// App-level system health (not owned by any feature module)
export { useHealth } from "./health/useHealth";
export type { HealthState } from "./health/useHealth";

// Information architecture (single source of truth for sidebar + home quick-nav)
export { ADMIN_NAV } from "./nav";
export type { AdminNavItem } from "./nav";
