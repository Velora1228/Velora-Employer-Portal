import type { LucideIcon } from "lucide-react";
import {
  LayoutDashboard,
  ChartPie,
  Inbox,
  Landmark,
  Users,
  ScrollText,
  ShieldCheck,
  History,
  Sparkles,
} from "lucide-react";
import type { Permission } from "./permissions";

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  /** visible if the viewer holds ANY of these; empty = always visible */
  permissions: Permission[];
  /** reserved for future work — visible but inert */
  reserved?: boolean;
  /** short description used in the command palette */
  hint?: string;
}

export interface NavGroup {
  id: string;
  label: string | null;
  items: NavItem[];
}

export const NAV: NavGroup[] = [
  {
    id: "primary",
    label: null,
    items: [
      {
        id: "home",
        label: "Operations",
        href: "/",
        icon: LayoutDashboard,
        permissions: ["portfolio:read"],
        hint: "Program health, approvals, exceptions and activity",
      },
      {
        id: "portfolio",
        label: "Portfolio",
        href: "/portfolio",
        icon: ChartPie,
        permissions: ["portfolio:read"],
        hint: "Exposure, delinquency, trends, vintage, concentration",
      },
      {
        id: "pipeline",
        label: "Advance pipeline",
        href: "/pipeline",
        icon: Inbox,
        permissions: ["request:read", "request:decide"],
        hint: "Requests, recommendations and decisions",
      },
      {
        id: "advances",
        label: "Advances",
        href: "/advances",
        icon: Landmark,
        permissions: ["request:read", "repayment:record", "repayment:adjust"],
        hint: "Servicing: schedules, ledger, delinquency",
      },
      {
        id: "roster",
        label: "Roster",
        href: "/roster",
        icon: Users,
        permissions: ["employee:read"],
        hint: "Employees, profiles, employment data, import",
      },
    ],
  },
  {
    id: "governance",
    label: "Governance",
    items: [
      {
        id: "policy",
        label: "Policy",
        href: "/policy",
        icon: ScrollText,
        permissions: ["policy:read"],
        hint: "Program configuration and version history",
      },
      {
        id: "oversight",
        label: "Oversight",
        href: "/oversight",
        icon: ShieldCheck,
        permissions: ["outcome:read", "monitor:read"],
        hint: "Decision quality, monitoring alerts, label transparency",
      },
      {
        id: "audit",
        label: "Audit",
        href: "/audit",
        icon: History,
        permissions: ["audit:read"],
        hint: "Immutable before/after trail",
      },
    ],
  },
  {
    id: "future",
    label: "Analytics",
    items: [
      {
        id: "insights",
        label: "Insights",
        href: "/insights",
        icon: Sparkles,
        permissions: ["portfolio:read"],
        reserved: true,
        hint: "Workforce analytics and AI — coming soon",
      },
    ],
  },
];
