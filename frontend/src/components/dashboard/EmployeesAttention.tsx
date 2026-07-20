"use client";

import Link from "next/link";
import { UserRoundCheck, ChevronRight, AlertOctagon, LogOut, CalendarClock, Flag } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { AttentionReason, EmployeeAttention, Tenant } from "@/lib/types";
import { currency, type StatusTone } from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { EmptyState } from "@/components/ui/EmptyState";
import s from "./dashboard.module.css";

const REASON_META: Record<AttentionReason, { label: string; tone: StatusTone; icon: LucideIcon }> = {
  delinquent_advance: { label: "Delinquent advance", tone: "critical", icon: AlertOctagon },
  resignation: { label: "Resignation", tone: "caution", icon: LogOut },
  contract_ending: { label: "Contract ending", tone: "caution", icon: CalendarClock },
  notice_flag: { label: "Notice flagged", tone: "info", icon: Flag },
};

export function EmployeesAttention({ items, tenant }: { items: EmployeeAttention[]; tenant: Tenant }) {
  return (
    <Widget
      title="Employees needing attention"
      icon={UserRoundCheck}
      count={items.length || undefined}
      action={{ label: "View roster", href: "/roster" }}
      className={s.wAttention}
      flush
    >
      {items.length === 0 ? (
        <EmptyState icon={UserRoundCheck} title="No employees need attention" description="Employees with a delinquent advance or an employment change that affects an outstanding balance appear here." />
      ) : (
        <div className={s.list}>
          {items.map((e) => {
            const meta = REASON_META[e.reason];
            const Icon = meta.icon;
            return (
              <Link key={e.employee_id} href={`/roster?employee=${e.employee_id}`} className={s.row}>
                <span className={s.reasonChip} data-tone={meta.tone} aria-label={meta.label}>
                  <Icon aria-hidden strokeWidth={2} />
                </span>
                <span className={s.rowMain}>
                  <span className={s.rowTitle}>{e.employee_name} <span style={{ color: "var(--faint)", fontWeight: 400 }}>· {e.employee_external_id}</span></span>
                  <span className={s.rowSub}>{e.detail}</span>
                </span>
                <span className={s.rowAside}>
                  {e.outstanding_amount !== null && (
                    <span className={s.rowAmount} data-numeric>{currency(e.outstanding_amount, tenant.currency, tenant.locale)}</span>
                  )}
                  <span className={s.rowSub}>{e.department}</span>
                </span>
                <ChevronRight className={s.rowChevron} aria-hidden />
              </Link>
            );
          })}
        </div>
      )}
    </Widget>
  );
}
