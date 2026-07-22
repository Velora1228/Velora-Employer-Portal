/* ============================================================================
   `src/shared/` — PROJECT-WIDE infrastructure, portal-agnostic by contract.

   This is the cross-portal layer every portal (admin today, employer next) may
   build on: the API client, the server-state cache, the auth/session boundary,
   and the theme primitive. It carries NO portal-specific UI, navigation, shell,
   RBAC surface, or domain concept — those live inside each portal.

   This barrel is the ONLY surface other code may import from `shared`
   (`@/shared`). Everything not re-exported here is internal; deep imports
   (`@/shared/api/client`) are banned by lint so this contract stays real.

   Dependency direction (lint-enforced): shared → shared only. `shared` may NOT
   import any portal (admin/*, app/*), which structurally forbids a cycle back
   into a portal.
   ========================================================================== */

// Server-state cache
export { AdminQueryProvider } from "./api/query";

// API client (each portal's api/ layer builds on this)
export { apiFetch, ApiError } from "./api/client";
export type { RequestOptions } from "./api/client";

// Auth / session boundary
export { AuthProvider, useAuth } from "./auth/AuthProvider";
export type { SessionUser, AuthStatus, LoginOutcome } from "./auth/types";

// Theme (light/dark) primitive
export { useThemeController } from "./theme/useThemeController";
export type { ThemeChoice } from "./theme/useThemeController";

// Backend system-health probe (platform infrastructure, not a portal domain)
export { useHealth } from "./health/useHealth";
export type { HealthState } from "./health/useHealth";
