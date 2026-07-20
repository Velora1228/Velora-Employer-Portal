"use client";

import Link from "next/link";
import { Zap, Inbox, Upload, UserPlus, Banknote, FileCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { can, type Permission, type Viewer } from "@/lib/permissions";
import { Widget } from "@/components/ui/Widget";
import { EmptyState } from "@/components/ui/EmptyState";
import s from "./dashboard.module.css";

interface Action { label: string; icon: LucideIcon; href: string; permission: Permission; }

const ACTIONS: Action[] = [
  { label: "Review approvals", icon: Inbox, href: "/pipeline", permission: "request:read" },
  { label: "Import roster", icon: Upload, href: "/roster", permission: "employee:import" },
  { label: "Add employee", icon: UserPlus, href: "/roster", permission: "employee:write" },
  { label: "Record payment", icon: Banknote, href: "/advances", permission: "repayment:record" },
  { label: "Publish policy", icon: FileCheck, href: "/policy", permission: "policy:manage" },
];

export function QuickActions({ viewer }: { viewer: Viewer }) {
  const available = ACTIONS.filter((a) => can(viewer, a.permission));
  return (
    <Widget title="Quick actions" icon={Zap} className={s.wQuick}>
      {available.length === 0 ? (
        <EmptyState icon={Zap} title="No actions for your role" description="Your role has read-only access to this program." />
      ) : (
        <div className={s.actions}>
          {available.map((a) => {
            const Icon = a.icon;
            return (
              <Link key={a.label} href={a.href} className={s.action}>
                <span className={s.actionIcon} aria-hidden><Icon strokeWidth={2} /></span>
                {a.label}
              </Link>
            );
          })}
        </div>
      )}
    </Widget>
  );
}
