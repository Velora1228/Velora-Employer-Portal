"use client";

import { CheckCircle2, AlertTriangle, ShieldAlert } from "lucide-react";
import type { DelinquencyState, OperationsData, Tenant } from "@/lib/types";
import { currency, percent, isObserved } from "@/lib/format";
import type { StatusTone } from "@/lib/format";
import s from "./dashboard.module.css";

export function VerdictBand({ data, tenant }: { data: OperationsData; tenant: Tenant }) {
  const { summary, earlyWarning, delinquency, freshness } = data;
  const late = (delinquency.buckets.dpd_60_89?.count ?? 0) + (delinquency.buckets.dpd_90_plus?.count ?? 0);
  const delinquent = earlyWarning.delinquent_advances;
  const riskStates: DelinquencyState[] = ["dpd_1_29", "dpd_30_59", "dpd_60_89", "dpd_90_plus"];
  const atRisk = riskStates.reduce(
    (n, k) => n + (delinquency.buckets[k]?.outstanding ?? 0), 0);

  let tone: StatusTone = "positive";
  let Icon = CheckCircle2;
  let title = "Program healthy";
  let text =
    `All ${summary.active_advances} active advances are current or performing. ` +
    `No advances are seriously past due as of this date.`;

  if (late > 0) {
    tone = "critical";
    Icon = ShieldAlert;
    title = `Action needed — ${late} advance${late > 1 ? "s" : ""} seriously past due`;
    text =
      `${late} advance${late > 1 ? "s are" : " is"} 60+ days past due. ` +
      `${currency(atRisk, tenant.currency, tenant.locale)} is outstanding across all delinquent advances, ` +
      `with ${earlyWarning.recent_defaults_30d} default${earlyWarning.recent_defaults_30d === 1 ? "" : "s"} recorded in the last 30 days.`;
  } else if (delinquent > 0) {
    tone = "caution";
    Icon = AlertTriangle;
    title = `Attention — ${delinquent} advance${delinquent > 1 ? "s" : ""} delinquent`;
    text =
      `${delinquent} advance${delinquent > 1 ? "s are" : " is"} 1–59 days past due (${currency(atRisk, tenant.currency, tenant.locale)} outstanding). ` +
      `None have reached serious delinquency yet — worth watching.`;
  }

  if (freshness.stale && tone === "positive") {
    tone = "caution";
    Icon = AlertTriangle;
    title = "Figures may be lagging";
    text = "Delinquency and outcome data haven’t been recomputed recently. The numbers below may not reflect the latest activity.";
  }

  const ceiling = tenant.max_portfolio_exposure;
  const usedPct = ceiling ? summary.outstanding_exposure / ceiling : null;

  return (
    <div className={s.verdict} data-tone={tone} role="status">
      <span className={s.verdictIcon} aria-hidden><Icon strokeWidth={2.25} /></span>
      <div className={s.verdictBody}>
        <p className={s.verdictTitle}>{title}</p>
        <p className={s.verdictText}>{text}</p>
      </div>
      <div className={s.verdictStats}>
        <div className={s.vStat}>
          <span className={s.vStatValue} data-numeric>
            {currency(summary.outstanding_exposure, tenant.currency, tenant.locale)}
          </span>
          <span className={s.vStatLabel}>
            Outstanding{usedPct !== null && ` · ${percent(usedPct, 0)} of limit`}
          </span>
        </div>
        <div className={s.vStat}>
          <span className={s.vStatValue} data-tone={delinquent > 0 || undefined} data-numeric>{delinquent}</span>
          <span className={s.vStatLabel}>Delinquent advances</span>
        </div>
        <div className={s.vStat}>
          <span className={s.vStatValue} data-numeric>{earlyWarning.recent_defaults_30d}</span>
          <span className={s.vStatLabel}>Defaults · last 30 days</span>
        </div>
        <div className={s.vStat}>
          <span className={isObserved(summary.on_time_repayment_rate) ? s.vStatValue : s.metricNull} data-numeric>
            {percent(summary.on_time_repayment_rate, 1)}
          </span>
          <span className={s.vStatLabel}>On-time repayment</span>
        </div>
      </div>
    </div>
  );
}
