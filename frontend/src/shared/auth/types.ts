/* Auth DTOs — mirror Backend/App/Schemas/auth.py. */

/** GET /auth/me — the authenticated user, portal-agnostic. Both the admin and
 *  employer portals read this shape from `useAuth().user`. `role` is the backend
 *  UserRole string (`company_admin`, `super_admin`, …); `isSuperAdmin` is the
 *  authoritative admin flag; `permissions` is the backend-computed permission
 *  set. */
export interface SessionUser {
  id: string;
  email: string;
  role: string;
  companyId: string | null;
  isSuperAdmin: boolean;
  mfaEnabled: boolean;
  permissions: string[];
  /** Set only for an employee login (role === "employee"): the linked employee
   *  record id and its roster handle (e.g. "NW-0001"). Null for staff/admins.
   *  The employee portal self-scopes its reads on `employeeId`. */
  employeeId: string | null;
  employeeExternalId: string | null;
}

/** POST /auth/login — exactly one branch is populated. */
export interface LoginResponse {
  status: "authenticated" | "mfa_required" | "password_reset_required";
  access_token?: string;
  token_type?: string;
  expires_in?: number;
  mfa_token?: string;
  reset_token?: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

/** Raw /auth/me shape from the backend (snake_case), mapped to SessionUser. */
export interface MeResponseRaw {
  id: string;
  email: string;
  role: string;
  company_id: string | null;
  is_super_admin: boolean;
  mfa_enabled: boolean;
  permissions: string[];
  employee_id: string | null;
  employee_external_id: string | null;
}

export type AuthStatus = "loading" | "authenticated" | "anonymous";

/** Result the login form acts on to decide which step to show next. */
export type LoginOutcome =
  | { kind: "authenticated" }
  | { kind: "mfa_required"; mfaToken: string }
  | { kind: "password_reset_required"; resetToken: string };
