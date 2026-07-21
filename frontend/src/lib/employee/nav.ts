/* ============================================================================
   Employee navigation. Owned shape (not the employer's permission-gated NAV) —
   employees are a single persona, so items gate on lightweight capabilities
   (feature flags on EmployeeSelf), never on RBAC roles.

   The request wizard (/employee/request) is intentionally NOT a nav item — it
   is entered from Explore Advance.
   ========================================================================== */

import type { LucideIcon } from "lucide-react";
import {
  LayoutDashboard, Compass, Wallet, FileText, UserRound, LifeBuoy,
} from "lucide-react";
import type { EmployeeCapabilities } from "./types";

export interface EmployeeNavItem {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  /** visible only if the employee holds this capability; omit = always visible */
  requires?: keyof EmployeeCapabilities;
  /** short description used in the command palette */
  hint?: string;
}

export interface EmployeeNavGroup {
  id: string;
  label: string | null;
  items: EmployeeNavItem[];
}

/* Task-focused sidebar: employees come to DO things. Eligibility is surfaced
   contextually (dashboard Financial Snapshot + Explore Advance) with a full
   /employee/eligibility page reachable from there; Notifications live in the
   top-bar notification center. Neither is a sidebar item. */
export const EMPLOYEE_NAV: EmployeeNavGroup[] = [
  {
    id: "primary",
    label: null,
    items: [
      { id: "home", label: "Dashboard", href: "/employee", icon: LayoutDashboard, hint: "Your standing, next deduction and anything that needs you" },
      { id: "explore", label: "Explore advance", href: "/employee/explore", icon: Compass, requires: "can_request", hint: "See what a salary advance would mean before you apply" },
      { id: "advances", label: "My advances", href: "/employee/advances", icon: Wallet, hint: "Balances, repayment schedule and history" },
    ],
  },
  {
    id: "account",
    label: "Account",
    items: [
      { id: "documents", label: "Documents", href: "/employee/documents", icon: FileText, requires: "can_view_documents", hint: "Agreements, schedules and program terms" },
      { id: "profile", label: "Profile", href: "/employee/profile", icon: UserRound, hint: "Your details, consent and preferences" },
      { id: "help", label: "Support", href: "/employee/help", icon: LifeBuoy, hint: "FAQs, contact HR and financial wellbeing" },
    ],
  },
];

/** Items the given employee can see, groups with no visible items removed. */
export function visibleNav(caps: EmployeeCapabilities): EmployeeNavGroup[] {
  return EMPLOYEE_NAV
    .map((g) => ({ ...g, items: g.items.filter((i) => !i.requires || caps[i.requires]) }))
    .filter((g) => g.items.length > 0);
}

/** Titles for routes reachable contextually / from the top bar, not the sidebar. */
const OFFPATH_TITLES: [string, string][] = [
  ["/employee/request", "Request an advance"],
  ["/employee/eligibility", "Your eligibility"],
  ["/employee/notifications", "Notifications"],
];

/** Page title for the topbar: label of the first item whose href matches. */
export function navTitle(pathname: string): string {
  for (const g of EMPLOYEE_NAV) {
    for (const i of g.items) {
      if (i.href === "/employee" ? pathname === "/employee" : pathname.startsWith(i.href)) return i.label;
    }
  }
  for (const [href, title] of OFFPATH_TITLES) {
    if (pathname.startsWith(href)) return title;
  }
  return "Velora";
}
