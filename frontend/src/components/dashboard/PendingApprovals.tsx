"use client";

import Link from "next/link";
import { Inbox, ChevronRight, CheckCircle2, PencilLine, XCircle, Ban, Zap } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ApprovalRecommendation, PendingApproval, Tenant } from "@/lib/types";
import { currency, RISK_META, type StatusTone } from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/ui/EmptyState";
import s from "./dashboard.module.css";

const REC_META: Record<ApprovalRecommendation, { label: string; tone: StatusTone; icon: LucideIcon }> = {
  approve: { label: "Approve", tone: "positive", icon: CheckCircle2 },
  modify: { label: "Modify", tone: "info", icon: PencilLine },
  reject: { label: "Reject", tone: "critical", icon: XCircle },
  not_eligible: { label: "Not eligible", tone: "neutral", icon: Ban },
};

function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}

export function PendingApprovals({ items, tenant, canDecide }: { items: PendingApproval[]; tenant: Tenant; canDecide: boolean }) {
  return (
    <Widget
      title="Pending approvals"
      icon={Inbox}
      count={items.length}
      action={{ label: canDecide ? "Review queue" : "View pipeline", href: "/pipeline" }}
      className={s.wApprovals}
      flush
    >
      {items.length === 0 ? (
        <EmptyState icon={Inbox} title="Nothing awaiting a decision" description="New advance requests appear here once the recommendation engine has assessed them." />
      ) : (
        <div className={s.list}>
          {items.map((a) => {
            const rec = REC_META[a.approval_recommendation];
            const risk = RISK_META[a.risk_classification];
            const modified = a.recommended_amount !== a.requested_amount && a.recommended_amount > 0;
            return (
              <Link key={a.request_id} href={`/pipeline?request=${a.request_id}`} className={s.row}>
                <span className={s.rowAvatar} aria-hidden>{initials(a.employee_name)}</span>
                <span className={s.rowMain}>
                  <span className={s.rowTitle}>
                    {a.employee_name}
                    {a.urgency === "expedited" && (
                      <span title="Expedited" aria-label="Expedited" style={{ marginLeft: 6, color: "var(--caution-fg)", display: "inline-flex", verticalAlign: "-2px" }}>
                        <Zap size={13} strokeWidth={2.5} aria-hidden />
                      </span>
                    )}
                  </span>
                  <span className={s.rowSub}>{a.employee_external_id} · {a.department}</span>
                </span>
                <span className={s.rowAside}>
                  <span className={s.apprAmounts}>
                    <span className={s.apprRec} data-numeric>
                      {currency(a.recommended_amount > 0 ? a.recommended_amount : a.requested_amount, tenant.currency, tenant.locale)}
                    </span>
                    {modified && (
                      <span className={s.apprReq} data-numeric>{currency(a.requested_amount, tenant.currency, tenant.locale)}</span>
                    )}
                  </span>
                  <span className={s.rowPills}>
                    <StatusPill tone={risk.tone} dot>{risk.label}</StatusPill>
                    <StatusPill tone={rec.tone} icon={rec.icon}>{rec.label}</StatusPill>
                  </span>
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
