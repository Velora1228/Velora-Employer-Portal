"use client";

import Link from "next/link";
import { AlertOctagon, ChevronRight, CheckCircle2 } from "lucide-react";
import type { RepaymentException, Tenant } from "@/lib/types";
import { currency, DELINQUENCY_META } from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/ui/EmptyState";
import s from "./dashboard.module.css";

function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}

export function RepaymentExceptions({ items, tenant }: { items: RepaymentException[]; tenant: Tenant }) {
  const sorted = [...items].sort((a, b) => b.days_past_due - a.days_past_due);
  return (
    <Widget
      title="Repayment exceptions"
      icon={AlertOctagon}
      count={items.length || undefined}
      action={{ label: "View advances", href: "/advances" }}
      className={s.wExceptions}
      flush
    >
      {sorted.length === 0 ? (
        <EmptyState icon={CheckCircle2} title="No repayment exceptions" description="Every active advance is current. Missed or late repayments will surface here." />
      ) : (
        <div className={s.list}>
          {sorted.map((e) => {
            const meta = DELINQUENCY_META[e.delinquency_state];
            return (
              <Link key={e.recommendation_id} href={`/advances?advance=${e.recommendation_id}`} className={s.row}>
                <span className={s.rowAvatar} aria-hidden>{initials(e.employee_name)}</span>
                <span className={s.rowMain}>
                  <span className={s.rowTitle}>{e.employee_name}</span>
                  <span className={s.rowSub}>
                    {e.employee_external_id} · {e.missed_installments} missed
                    {e.first_payment_default && " · first-payment default"}
                  </span>
                </span>
                <span className={s.rowAside}>
                  <span className={s.rowAmount} data-numeric>{currency(e.outstanding_amount, tenant.currency, tenant.locale)}</span>
                  <StatusPill tone={meta.tone} dot>{e.days_past_due} DPD</StatusPill>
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
