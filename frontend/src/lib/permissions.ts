/* ============================================================================
   RBAC — mirrors App/Core/rbac.py (permission-based, not role-based).
   Nav and widgets gate on permissions; roles are just permission bundles.
   ========================================================================== */

export type Permission =
  | "portfolio:read"
  | "request:read"
  | "request:decide"
  | "recommendation:read"
  | "repayment:record"
  | "repayment:adjust"
  | "employee:read"
  | "employee:write"
  | "employee:import"
  | "employee:manage"
  | "policy:read"
  | "policy:manage"
  | "outcome:read"
  | "monitor:read"
  | "audit:read";

export type Role =
  | "hr_manager"
  | "finance_officer"
  | "company_admin"
  | "compliance_officer";

export const ROLE_PERMISSIONS: Record<Role, Permission[]> = {
  hr_manager: [
    "employee:read", "employee:write", "employee:import",
    "request:read", "recommendation:read", "policy:read", "portfolio:read",
  ],
  finance_officer: [
    "request:read", "request:decide", "recommendation:read", "policy:read",
    "employee:read", "repayment:record", "portfolio:read",
  ],
  company_admin: [
    "employee:read", "employee:write", "employee:import", "employee:manage",
    "request:read", "recommendation:read", "policy:read", "policy:manage",
    "repayment:record", "repayment:adjust", "audit:read", "portfolio:read",
  ],
  compliance_officer: [
    "request:read", "recommendation:read", "policy:read",
    "monitor:read", "audit:read", "outcome:read", "portfolio:read",
  ],
};

export const ROLE_LABELS: Record<Role, string> = {
  hr_manager: "HR Manager",
  finance_officer: "Finance Officer",
  company_admin: "Company Admin",
  compliance_officer: "Compliance Officer",
};

export interface Viewer {
  name: string;
  email: string;
  role: Role;
}

export function can(viewer: Viewer, permission: Permission): boolean {
  return ROLE_PERMISSIONS[viewer.role].includes(permission);
}

export function canAny(viewer: Viewer, permissions: Permission[]): boolean {
  return permissions.some((p) => can(viewer, p));
}
