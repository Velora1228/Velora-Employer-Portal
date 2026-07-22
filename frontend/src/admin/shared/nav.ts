import {
  LayoutDashboard,
  Building2,
  Users,
  Activity,
  BrainCircuit,
  ShieldCheck,
  Settings,
  type LucideIcon,
} from "lucide-react";

/* The admin portal's information architecture, as a static nav skeleton.
   All seven top-level slots exist from Slice 0 so the structure is visible and
   stable; only the ones with a wired surface are navigable. The rest render as
   disabled "Soon" items (same pattern as the employer portal), reserving the
   slot without implying a capability that isn't there yet. */

export interface AdminNavItem {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  /** true → shown disabled with a "Soon" chip (no route yet). */
  reserved?: boolean;
  hint?: string;
}

export const ADMIN_NAV: AdminNavItem[] = [
  { id: "overview", label: "Overview", href: "/admin", icon: LayoutDashboard },
  {
    id: "companies",
    label: "Companies",
    href: "/admin/companies",
    icon: Building2,
    reserved: true,
    hint: "Company onboarding — arrives in the next slice.",
  },
  {
    id: "users",
    label: "Users",
    href: "/admin/users",
    icon: Users,
    reserved: true,
    hint: "Platform-wide user management.",
  },
  {
    id: "operations",
    label: "Operations",
    href: "/admin/operations",
    icon: Activity,
    reserved: true,
    hint: "Delinquency, labels, and monitoring.",
  },
  {
    id: "ml",
    label: "ML Platform",
    href: "/admin/ml",
    icon: BrainCircuit,
    reserved: true,
    hint: "Model registry, performance, and promotion.",
  },
  {
    id: "compliance",
    label: "Compliance",
    href: "/admin/compliance",
    icon: ShieldCheck,
    reserved: true,
    hint: "Audit logs and oversight.",
  },
  {
    id: "settings",
    label: "Settings",
    href: "/admin/settings",
    icon: Settings,
    reserved: true,
    hint: "Platform configuration.",
  },
];
