"use client";

import { useMemo } from "react";
import {
  ChartPie, Wallet, Activity, GitBranch, Layers, ServerCrash, RotateCw, TrendingUp,
} from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { getPortfolioData } from "@/lib/fixtures";
import type { PortfolioData, Tenant } from "@/lib/types";
import {
  currency, currencyCompact, percent, count as fmtCount, isObserved,
  monthShort, cohortLabel, NOT_OBSERVED,
} from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { Tabs, type TabDef } from "@/components/ui/Tabs";
import { InfoTip } from "@/components/ui/InfoTip";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { DelinquencySpine } from "@/components/dashboard/DelinquencySpine";
import { AreaChart } from "./AreaChart";
import { VBars } from "./VBars";
import { BarList, type BarItem } from "./BarList";
import { RollRateMatrix } from "./RollRateMatrix";
import p from "./portfolio.module.css";

type Tone = "positive" | "caution" | "critical" | undefined;

function Metric({ label, value, tone, tip, isNull, sub }: {
  label: string; value: string; tone?: Tone; tip?: string; isNull?: boolean; sub?: string;
}) {
  return (
    <div className={p.metric}>
      <span className={p.metricLabel}>{label}{tip && <InfoTip label={tip} />}</span>
      <span className={isNull ? p.metricNull : p.metricValue} data-tone={tone} data-numeric>{value}</span>
      {sub && <span className={p.metricSub}>{sub}</span>}
    </div>
  );
}

export function PortfolioView() {
  const { scenario, stale, uiState, tenant, reload } = usePortal();
  const data = useMemo(() => getPortfolioData(scenario, stale), [scenario, stale]);
  const cur = (n: number) => currency(n, tenant.currency, tenant.locale);

  if (uiState === "error") {
    return (
      <div className={p.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}>
            <ServerCrash aria-hidden strokeWidth={2} />
          </span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load portfolio analytics</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }

  if (uiState === "loading") {
    return (
      <div className={p.page}>
        <div className={p.intro}><Skeleton width="14rem" height="1.3rem" /><Skeleton width="24rem" height="0.9rem" /></div>
        <Skeleton height="2.5rem" radius="var(--radius-md)" />
        <div className={p.grid2}>
          {[0, 1].map((i) => (
            <div key={i} style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-md)", display: "flex", flexDirection: "column", gap: "var(--space-sm)" }}>
              <Skeleton width="40%" height="0.9rem" />
              <Skeleton height="7rem" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (data.summary.funded_advances === 0) {
    return (
      <div className={p.page}>
        <div className={p.surfaceState}>
          <EmptyState
            icon={ChartPie}
            title="No portfolio data yet"
            description="Portfolio analytics — exposure, delinquency, trends and concentration — populate once employees begin taking advances under your program."
          />
        </div>
      </div>
    );
  }

  const tabs: TabDef[] = [
    { id: "overview", label: "Overview", icon: ChartPie, content: <Overview data={data} tenant={tenant} cur={cur} /> },
    { id: "repayment", label: "Repayment performance", icon: Wallet, content: <Repayment data={data} /> },
    { id: "trends", label: "Trends & vintage", icon: TrendingUp, content: <Trends data={data} tenant={tenant} cur={cur} /> },
    { id: "rollrates", label: "Roll rates", icon: GitBranch, content: <RollRates data={data} /> },
    { id: "concentration", label: "Concentration", icon: Layers, content: <Concentration data={data} tenant={tenant} cur={cur} /> },
  ];

  return (
    <div className={p.page}>
      <div className={p.intro}>
        <h2 className={p.introTitle}>Portfolio analytics</h2>
        <p className={p.introSub}>
          The health of {tenant.name}’s advance book in depth — exposure, delinquency,
          repayment behaviour, cohort seasoning and concentration. Every figure traces to the
          versioned record behind it.
        </p>
      </div>
      <Tabs tabs={tabs} />
    </div>
  );
}

/* ----------------------------- Overview -------------------------------- */
function Overview({ data, tenant, cur }: { data: PortfolioData; tenant: Tenant; cur: (n: number) => string }) {
  const { summary, delinquency, earlyWarning } = data;
  const ceiling = tenant.max_portfolio_exposure;
  const usedPct = ceiling ? summary.outstanding_exposure / ceiling : null;
  const meterTone = usedPct === null ? undefined : usedPct > 0.95 ? "critical" : usedPct > 0.8 ? "caution" : undefined;

  return (
    <div className={p.grid2}>
      <Widget title="Exposure & scale" icon={Wallet}>
        <div className={p.body}>
          <div className={p.exposure}>
            <span className={p.exposureLabel}>
              Outstanding exposure
              <InfoTip label="Sum of unpaid principal across all active advances. Updates live." />
            </span>
            <span className={p.exposureValue} data-numeric>{cur(summary.outstanding_exposure)}</span>
            {ceiling && (
              <div className={p.ceiling}>
                <div className={p.ceilingMeta}>
                  <span>Program limit</span>
                  <span><strong data-numeric>{percent(usedPct, 0)}</strong> of {currencyCompact(ceiling, tenant.currency, tenant.locale)}</span>
                </div>
                <div className={p.meter} role="meter" aria-valuenow={Math.round((usedPct ?? 0) * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Exposure against program limit">
                  <div className={p.meterFill} data-tone={meterTone} style={{ width: `${Math.min(100, (usedPct ?? 0) * 100)}%` }} />
                </div>
              </div>
            )}
          </div>
          <div className={p.metrics} style={{ marginTop: "var(--space-lg)" }}>
            <Metric label="Active advances" value={fmtCount(summary.active_advances)} />
            <Metric label="Employees" value={fmtCount(summary.employees_with_advances)} />
            <Metric label="Avg advance" value={cur(summary.average_advance_size)} />
            <Metric label="Total disbursed" value={cur(summary.total_disbursed)} sub={`${fmtCount(summary.funded_advances)} lifetime`} />
          </div>
        </div>
      </Widget>

      <Widget title="Performance & risk" icon={Activity}>
        <div className={`${p.body} ${p.metrics}`}>
          <Metric label="Default rate" value={percent(summary.default_rate, 1)} isNull={!isObserved(summary.default_rate)}
            tone={isObserved(summary.default_rate) && summary.default_rate > 0.03 ? "caution" : undefined}
            tip="Share of matured advances that defaulted, per the active label definition." />
          <Metric label="Write-off rate" value={percent(summary.write_off_rate, 1)} isNull={!isObserved(summary.write_off_rate)}
            tip="Share of advances written off as a loss." />
          <Metric label="On-time repayment" value={percent(summary.on_time_repayment_rate, 1)} isNull={!isObserved(summary.on_time_repayment_rate)}
            tone={isObserved(summary.on_time_repayment_rate) && summary.on_time_repayment_rate >= 0.9 ? "positive" : undefined} />
          <Metric label="First-payment default" value={percent(earlyWarning.first_payment_default_rate, 1)} isNull={!isObserved(earlyWarning.first_payment_default_rate)}
            tip="Advances that missed their very first installment — an early distress signal." />
          <Metric label="Delinquent advances" value={fmtCount(earlyWarning.delinquent_advances)} tone={earlyWarning.delinquent_advances > 0 ? "caution" : undefined} />
          <Metric label="Defaults · 30 days" value={fmtCount(earlyWarning.recent_defaults_30d)} tone={earlyWarning.recent_defaults_30d > 0 ? "critical" : undefined} />
        </div>
      </Widget>

      <Widget title="Delinquency distribution" icon={ChartPie} count={`${summary.active_advances} active`} className={p.span2}>
        <div className={p.body}>
          <DelinquencySpine buckets={delinquency.buckets} tenant={tenant} showHeader={false} />
        </div>
      </Widget>
    </div>
  );
}

/* ------------------------- Repayment performance ------------------------ */
function Repayment({ data }: { data: PortfolioData }) {
  const r = data.repayment;
  const observed = isObserved(r.on_time_rate);
  const onTime = observed ? Math.round(r.paid * (r.on_time_rate as number)) : 0;
  const paidLate = observed ? Math.max(0, r.paid - onTime) : 0;
  const upcoming = Math.max(0, r.installments - r.paid - r.missed - r.partial);

  const segs = observed
    ? [
        { label: "On time", value: onTime, color: "var(--positive-solid)" },
        { label: "Paid late", value: paidLate, color: "var(--caution-solid)" },
        { label: "Partial", value: r.partial, color: "var(--caution-solid)" },
        { label: "Missed", value: r.missed, color: "var(--critical-solid)" },
        { label: "Upcoming", value: upcoming, color: "var(--neutral-solid)" },
      ]
    : [
        { label: "Paid", value: r.paid, color: "var(--positive-solid)" },
        { label: "Upcoming", value: upcoming, color: "var(--neutral-solid)" },
      ];
  const total = segs.reduce((n, s) => n + s.value, 0) || 1;

  return (
    <div className={p.grid2}>
      <Widget title="Installment performance" icon={Wallet} className={p.span2}>
        <div className={p.body}>
          <div className={p.breakdown}>
            <div className={p.breakdownBar} role="img" aria-label={segs.map((s) => `${s.label} ${s.value}`).join(", ")}>
              {segs.filter((s) => s.value > 0).map((s) => (
                <div key={s.label} className={p.bseg} style={{ flexGrow: s.value, flexBasis: 0, background: s.color }} title={`${s.label}: ${s.value}`} />
              ))}
            </div>
            <div className={p.breakdownLegend}>
              {segs.map((s) => (
                <span key={s.label} className={p.blegend}>
                  <span className={p.blegendDot} style={{ background: s.color }} aria-hidden />
                  {s.label} <span className={p.blegendVal} data-numeric>{fmtCount(s.value)}</span>
                  <span className={p.metricSub}>({percent(s.value / total, 0)})</span>
                </span>
              ))}
            </div>
          </div>
          {!observed && <p className={p.note}>On-time performance isn’t observed yet — installments are still within their first due windows. It will populate as payments come due.</p>}
        </div>
      </Widget>

      <Widget title="Key rates" icon={Activity}>
        <div className={`${p.body} ${p.metrics}`}>
          <Metric label="On-time rate" value={percent(r.on_time_rate, 1)} isNull={!observed}
            tone={observed && (r.on_time_rate as number) >= 0.9 ? "positive" : undefined}
            tip="Installments paid on or before their due date, of those due." />
          <Metric label="Avg days to pay" value={isObserved(r.avg_days_to_pay) ? `${r.avg_days_to_pay!.toFixed(1)} days` : NOT_OBSERVED} isNull={!isObserved(r.avg_days_to_pay)} />
        </div>
      </Widget>

      <Widget title="Installment counts" icon={Layers}>
        <div className={`${p.body} ${p.metrics}`}>
          <Metric label="Scheduled" value={fmtCount(r.installments)} />
          <Metric label="Paid" value={fmtCount(r.paid)} tone="positive" />
          <Metric label="Partial" value={fmtCount(r.partial)} tone={r.partial > 0 ? "caution" : undefined} />
          <Metric label="Missed" value={fmtCount(r.missed)} tone={r.missed > 0 ? "critical" : undefined} />
        </div>
      </Widget>
    </div>
  );
}

/* --------------------------- Trends & vintage --------------------------- */
function Trends({ data, tenant, cur }: { data: PortfolioData; tenant: Tenant; cur: (n: number) => string }) {
  const hasTrend = data.trends.length >= 2;
  const matureRates = data.vintage.filter((v) => v.mature && isObserved(v.default_rate)).map((v) => v.default_rate as number);
  const rateMax = Math.max(...matureRates, 0.02) * 1.25;

  const vintageItems: BarItem[] = data.vintage.map((v) => ({
    id: v.cohort,
    label: cohortLabel(v.cohort, tenant.locale),
    value: isObserved(v.default_rate) ? (v.default_rate as number) : 0,
    valueLabel: isObserved(v.default_rate) ? percent(v.default_rate, 1) : "Maturing",
    sub: `${fmtCount(v.count)} advances · ${cur(v.disbursed)}`,
    tone: isObserved(v.default_rate) ? ((v.default_rate as number) > 0.03 ? "caution" : "positive") : undefined,
    nullNote: isObserved(v.default_rate) ? undefined : "Not yet mature — default rate pending",
  }));

  return (
    <div className={p.grid2}>
      <Widget title="Monthly disbursement" icon={TrendingUp} className={p.span2}>
        <div className={p.body}>
          {hasTrend ? (
            <AreaChart
              points={data.trends.map((t) => ({ label: t.month, value: t.disbursed }))}
              valueFormat={(n) => currencyCompact(n, tenant.currency, tenant.locale)}
              tickFormat={(l) => monthShort(l, tenant.locale)}
              caption="Monthly amount disbursed"
            />
          ) : <p className={p.note}>Not enough history to chart a trend yet.</p>}
        </div>
      </Widget>

      <Widget title="Advances funded / month" icon={Layers}>
        <div className={p.body}>
          <VBars bars={data.trends.map((t) => ({ label: t.month, value: t.advances }))} tone="brand" valueFormat={fmtCount}
            tickFormat={(l) => monthShort(l, tenant.locale)} caption="Advances funded per month" />
        </div>
      </Widget>

      <Widget title="Defaults / month" icon={Activity}>
        <div className={p.body}>
          <VBars bars={data.trends.map((t) => ({ label: t.month, value: t.defaults }))} tone="critical" valueFormat={fmtCount}
            tickFormat={(l) => monthShort(l, tenant.locale)} caption="Defaults recorded per month" />
        </div>
      </Widget>

      <Widget title="Vintage default rates by cohort" icon={GitBranch} className={p.span2}>
        <div className={p.body}>
          <BarList items={vintageItems} maxValue={rateMax} />
          <p className={p.note}>Each cohort is the set of advances disbursed in that month. Recent cohorts haven’t seasoned long enough to record a default rate.</p>
        </div>
      </Widget>
    </div>
  );
}

/* ------------------------------ Roll rates ------------------------------ */
function RollRates({ data }: { data: PortfolioData }) {
  const enough = data.rollRates.length > 1;
  return (
    <div className={p.grid2}>
      <Widget title="Delinquency roll rates" icon={GitBranch} className={p.span2}>
        <div className={p.body}>
          {enough ? (
            <>
              <RollRateMatrix rows={data.rollRates} />
              <p className={p.note}>
                How advances migrated between delinquency states over the period. Reading down a row shows where advances that
                started in that state ended up — cure (moving left / to settled) or deterioration (moving right / to written-off).
              </p>
            </>
          ) : (
            <EmptyState icon={GitBranch} title="Not enough transition history" description="Roll rates need at least one recompute interval of state changes. They’ll appear as the book ages." />
          )}
        </div>
      </Widget>
    </div>
  );
}

/* ----------------------------- Concentration ---------------------------- */
function Concentration({ data, tenant, cur }: { data: PortfolioData; tenant: Tenant; cur: (n: number) => string }) {
  const { concentration } = data;
  const total = data.summary.outstanding_exposure || 1;
  const deptItems: BarItem[] = Object.entries(concentration.by_department)
    .sort((a, b) => b[1] - a[1])
    .map(([dept, amt]) => ({
      id: dept, label: dept, value: amt, valueLabel: cur(amt),
      sub: percent(amt / total, 0), tone: amt / total > 0.35 ? "caution" : "brand",
    }));
  const typeItems: BarItem[] = Object.entries(concentration.by_employment_type)
    .sort((a, b) => b[1] - a[1])
    .map(([t, amt]) => ({
      id: t, label: t.replace(/_/g, " "), value: amt, valueLabel: cur(amt), sub: percent(amt / total, 0), tone: "info",
    }));

  return (
    <div className={p.grid2}>
      <Widget title="Exposure by department" icon={Layers}>
        <div className={p.body}><BarList items={deptItems} /></div>
      </Widget>
      <Widget title="Exposure by employment type" icon={Layers}>
        <div className={p.body}><BarList items={typeItems} /></div>
      </Widget>
      <Widget title="Largest single exposures" icon={Activity} className={p.span2}>
        <div className={p.body}>
          <div className={p.expList}>
            {concentration.top_exposures.map((e, i) => (
              <div className={p.expRow} key={e.employee_id}>
                <span className={p.expRank} data-numeric>{i + 1}</span>
                <span className={p.expMain}>
                  <span className={p.expName}>{e.employee_name}</span>
                  <span className={p.expDept}>{e.department}</span>
                </span>
                <span className={p.expAmt} data-numeric>{cur(e.outstanding)}</span>
              </div>
            ))}
          </div>
          <p className={p.note}>Concentration uses only non-protected dimensions (department, employment type). It never draws on the quarantined monitoring attributes.</p>
        </div>
      </Widget>
    </div>
  );
}
