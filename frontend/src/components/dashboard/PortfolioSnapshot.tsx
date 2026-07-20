"use client";

import { ChartPie } from "lucide-react";
import type { OperationsData, Tenant } from "@/lib/types";
import { currency, currencyCompact, percent, count as fmtCount, isObserved } from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { InfoTip } from "@/components/ui/InfoTip";
import { DelinquencySpine } from "./DelinquencySpine";
import s from "./dashboard.module.css";

function Metric({
  label, value, tone, tip, isNull,
}: { label: string; value: string; tone?: "positive" | "caution" | "critical"; tip?: string; isNull?: boolean }) {
  return (
    <div className={s.metric}>
      <span className={s.metricLabelRow}>
        <span className={s.metricLabel}>{label}</span>
        {tip && <InfoTip label={tip} />}
      </span>
      <span className={isNull ? s.metricNull : s.metricValue} data-tone={tone} data-numeric>{value}</span>
    </div>
  );
}

export function PortfolioSnapshot({ data, tenant }: { data: OperationsData; tenant: Tenant }) {
  const { summary, delinquency } = data;
  const ceiling = tenant.max_portfolio_exposure;
  const usedPct = ceiling ? summary.outstanding_exposure / ceiling : null;
  const meterTone = usedPct === null ? undefined : usedPct > 0.95 ? "critical" : usedPct > 0.8 ? "caution" : undefined;

  return (
    <Widget title="Portfolio health" icon={ChartPie} action={{ label: "View portfolio", href: "/portfolio" }} className={s.wSnapshot}>
      <div className={s.snapBody}>
        <div className={s.exposure}>
          <span className={s.exposureLabelRow}>
            <span className={s.exposureLabel}>Outstanding exposure</span>
            <InfoTip label="Sum of unpaid principal across all active advances. Updates live — independent of the recompute cadence." />
          </span>
          <span className={s.exposureValue} data-numeric>
            {currency(summary.outstanding_exposure, tenant.currency, tenant.locale)}
          </span>
          {ceiling && (
            <div className={s.ceiling}>
              <div className={s.ceilingMeta}>
                <span>Program limit</span>
                <span><strong data-numeric>{percent(usedPct, 0)}</strong> of {currencyCompact(ceiling, tenant.currency, tenant.locale)}</span>
              </div>
              <div className={s.meter} role="meter" aria-valuenow={Math.round((usedPct ?? 0) * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Exposure against program limit">
                <div className={s.meterFill} data-tone={meterTone} style={{ width: `${Math.min(100, (usedPct ?? 0) * 100)}%` }} />
              </div>
            </div>
          )}
        </div>

        <div className={s.metricStrip}>
          <Metric label="Active advances" value={fmtCount(summary.active_advances)} />
          <Metric label="Employees" value={fmtCount(summary.employees_with_advances)} />
          <Metric label="Avg advance" value={currency(summary.average_advance_size, tenant.currency, tenant.locale)} />
          <Metric
            label="Default rate"
            value={percent(summary.default_rate, 1)}
            isNull={!isObserved(summary.default_rate)}
            tone={isObserved(summary.default_rate) && summary.default_rate > 0.03 ? "caution" : undefined}
            tip="Share of matured advances that defaulted, per the active label definition. Null until advances mature."
          />
          <Metric
            label="Write-off rate"
            value={percent(summary.write_off_rate, 1)}
            isNull={!isObserved(summary.write_off_rate)}
            tip="Share of advances written off as a loss. Null until advances mature."
          />
        </div>

        <DelinquencySpine buckets={delinquency.buckets} tenant={tenant} />
      </div>
    </Widget>
  );
}
