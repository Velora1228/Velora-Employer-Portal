"use client";

import { Rocket, ServerCrash, RotateCw } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { can } from "@/lib/permissions";
import { shortDate } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { EmptyState } from "@/components/ui/EmptyState";
import { VerdictBand } from "./VerdictBand";
import { PortfolioSnapshot } from "./PortfolioSnapshot";
import { QuickActions } from "./QuickActions";
import { PendingApprovals } from "./PendingApprovals";
import { SystemAlerts } from "./SystemAlerts";
import { RepaymentExceptions } from "./RepaymentExceptions";
import { EmployeesAttention } from "./EmployeesAttention";
import { RecentActivity } from "./RecentActivity";
import s from "./dashboard.module.css";

function greeting(hour: number): string {
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function OperationsDashboard() {
  const { data, tenant, viewer, now, uiState, reload } = usePortal();
  const firstName = viewer.name.split(" ")[0];

  const Header = (
    <div className={s.greeting}>
      <h1 className={s.greetingTitle}>{greeting(now.getHours())}, {firstName}</h1>
      <p className={s.greetingSub}>Here’s where {tenant.name}’s advance program stands today.</p>
    </div>
  );

  /* ---- Error: degrade the whole surface, keep as-of + retry ------------- */
  if (uiState === "error") {
    return (
      <div className={s.page}>
        {Header}
        <div className={s.surfaceState}>
          <div className={s.errorCard}>
            <span className={s.errorIcon} aria-hidden><ServerCrash strokeWidth={2} /></span>
            <p className={s.errorTitle}>Couldn’t load the operations data</p>
            <p className={s.errorText}>
              The request to load your portfolio and workforce data failed. Your data is safe — this is a display error.
            </p>
            <p className={s.errorMeta}>As of {shortDate(data.freshness.as_of, tenant.locale)}</p>
            <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>
              Try again
            </Button>
          </div>
        </div>
      </div>
    );
  }

  if (uiState === "loading") {
    return <div className={s.page}>{Header}<DashboardSkeleton /></div>;
  }

  /* ---- Empty tenant: teach the interface -------------------------------- */
  const emptyTenant =
    data.summary.funded_advances === 0 && data.pendingApprovals.length === 0;
  if (emptyTenant) {
    return (
      <div className={s.page}>
        {Header}
        <div className={s.grid}>
          <div className={s.wVerdict}>
            <div className={s.verdict} data-tone="info">
              <span className={s.verdictIcon} aria-hidden><Rocket strokeWidth={2.25} /></span>
              <div className={s.verdictBody}>
                <p className={s.verdictTitle}>Your program is live</p>
                <p className={s.verdictText}>
                  Your roster is loaded and the advance program is ready. Advances will appear here
                  as employees request them — you’ll then see portfolio health, approvals and repayment
                  activity on this dashboard.
                </p>
              </div>
            </div>
          </div>
          {can(viewer, "employee:read") && <QuickActions viewer={viewer} />}
          <RecentActivity items={data.activity} now={now} />
        </div>
      </div>
    );
  }

  /* ---- Default ---------------------------------------------------------- */
  return (
    <div className={s.page}>
      {Header}
      <div className={s.grid}>
        {can(viewer, "portfolio:read") && <div className={s.wVerdict}><VerdictBand data={data} tenant={tenant} /></div>}
        {can(viewer, "portfolio:read") && <PortfolioSnapshot data={data} tenant={tenant} />}
        <QuickActions viewer={viewer} />
        {can(viewer, "request:read") && (
          <PendingApprovals items={data.pendingApprovals} tenant={tenant} canDecide={can(viewer, "request:decide")} />
        )}
        <SystemAlerts items={data.alerts} now={now} />
        {can(viewer, "request:read") && <RepaymentExceptions items={data.exceptions} tenant={tenant} />}
        {can(viewer, "employee:read") && <RecentActivity items={data.activity} now={now} />}
        {can(viewer, "employee:read") && <EmployeesAttention items={data.attention} tenant={tenant} />}
      </div>
    </div>
  );
}

/* Layout-preserving skeleton for the initial/refetch load. */
function DashboardSkeleton() {
  const box = (h: number) => (
    <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-md)", display: "flex", flexDirection: "column", gap: "var(--space-sm)" }}>
      <Skeleton width="40%" height="0.9rem" />
      {Array.from({ length: h }).map((_, i) => <Skeleton key={i} height="2.25rem" />)}
    </div>
  );
  return (
    <div className={s.grid}>
      <div className={s.wVerdict}><Skeleton height="6.5rem" radius="var(--radius-xl)" /></div>
      <div className={s.wSnapshot}>{box(4)}</div>
      <div className={s.wQuick}>{box(3)}</div>
      <div className={s.wApprovals}>{box(4)}</div>
      <div className={s.wAlerts}>{box(3)}</div>
      <div className={s.wExceptions}>{box(3)}</div>
      <div className={s.wActivity}>{box(3)}</div>
    </div>
  );
}
