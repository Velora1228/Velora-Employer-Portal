"use client";

import { useMemo } from "react";
import { ShieldCheck, Scale, Bell, Tag, AlertTriangle, Info, CheckCircle2, Activity, Lock, ServerCrash, RotateCw } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { getOversightData } from "@/lib/fixtures";
import type { OversightData } from "@/lib/types";
import { canAny } from "@/lib/permissions";
import { percent, count as fmtCount, isObserved, shortDate, SEVERITY_META } from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { Tabs, type TabDef } from "@/components/ui/Tabs";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import s from "./oversight.module.css";

export function OversightView() {
  const { scenario, stale, uiState, viewer, tenant, reload } = usePortal();
  const data = useMemo(() => getOversightData(scenario, stale), [scenario, stale]);

  if (!canAny(viewer, ["outcome:read", "monitor:read"])) {
    return (
      <div className={s.surfaceState}>
        <EmptyState icon={Lock} title="Oversight is limited to compliance"
          description="Decision-quality analytics, monitoring findings and label transparency are available to the Compliance Officer role. Your role doesn’t have access to this section." />
      </div>
    );
  }

  if (uiState === "error") {
    return (
      <div className={s.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}><ServerCrash aria-hidden strokeWidth={2} /></span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load oversight</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }

  const tabs: TabDef[] = [
    { id: "quality", label: "Decision quality", icon: Scale, content: <DecisionQualityTab data={data} /> },
    { id: "alerts", label: "Monitoring alerts", icon: Bell, content: <AlertsTab data={data} /> },
    { id: "labels", label: "Label transparency", icon: Tag, content: <LabelsTab data={data} /> },
  ];

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Oversight</h2>
        <p className={s.introSub}>Compliance view for {tenant.name} — how decisions perform against realized outcomes, the monitoring findings the platform has raised, and the outcome labels that ground it all.</p>
      </div>
      <Tabs tabs={tabs} />
    </div>
  );
}

function DecisionQualityTab({ data }: { data: OversightData }) {
  const q = data.decisionQuality;
  const observed = isObserved(q.override_bad_rate) && isObserved(q.non_override_bad_rate);
  const worse = observed && (q.override_bad_rate as number) > (q.non_override_bad_rate as number);
  const maxRate = observed ? Math.max(q.override_bad_rate as number, q.non_override_bad_rate as number) * 1.3 : 1;

  return (
    <div className={s.grid2}>
      <Widget title="Decisions" icon={Scale}>
        <div className={`${s.body} ${s.metrics}`}>
          <Metric label="Decisions made" value={fmtCount(q.decided)} />
          <Metric label="Approved" value={fmtCount(q.approved)} />
          <Metric label="Approval rate" value={percent(q.approval_rate, 1)} />
          <Metric label="Overrides" value={fmtCount(q.overrides)} />
          <Metric label="Override rate" value={percent(q.override_rate, 1)} />
          <Metric label="With matured outcome" value={fmtCount(q.labeled)} />
        </div>
      </Widget>

      <Widget title="Override quality" icon={Activity}>
        <div className={s.body}>
          {observed ? (
            <>
              <div className={s.compare}>
                <div className={s.compareRow}>
                  <div className={s.compareTop}>
                    <span className={s.compareLabel}>When the engine was overridden</span>
                    <span className={s.compareVal} data-numeric>{percent(q.override_bad_rate, 1)} bad</span>
                  </div>
                  <div className={s.compareBar}><span className={s.compareFill} style={{ width: `${((q.override_bad_rate as number) / maxRate) * 100}%`, background: "var(--critical-solid)" }} /></div>
                </div>
                <div className={s.compareRow}>
                  <div className={s.compareTop}>
                    <span className={s.compareLabel}>When the recommendation was followed</span>
                    <span className={s.compareVal} data-numeric>{percent(q.non_override_bad_rate, 1)} bad</span>
                  </div>
                  <div className={s.compareBar}><span className={s.compareFill} style={{ width: `${((q.non_override_bad_rate as number) / maxRate) * 100}%`, background: "var(--positive-solid)" }} /></div>
                </div>
              </div>
              <div className={s.verdict} data-tone={worse ? "critical" : "positive"}>
                {worse ? <AlertTriangle aria-hidden /> : <CheckCircle2 aria-hidden />}
                <p className={s.verdictText}>
                  {worse
                    ? <>Human overrides are <strong>underperforming the engine</strong> — they reached a bad outcome {percent(q.override_bad_rate, 0)} of the time versus {percent(q.non_override_bad_rate, 0)} when the recommendation was followed. Worth reviewing recent override decisions.</>
                    : <>Human overrides are performing in line with or better than the engine on realized outcomes.</>}
                </p>
              </div>
              <p className={s.note}>Measured on the {fmtCount(q.labeled)} decisions with a matured outcome label under definition v{q.definition_version}.</p>
            </>
          ) : (
            <EmptyState icon={Scale} title="Not enough matured outcomes yet" description="Override quality compares realized bad-outcome rates for overridden vs. engine-followed decisions. It populates once decisions reach maturity." />
          )}
        </div>
      </Widget>
    </div>
  );
}

function AlertsTab({ data }: { data: OversightData }) {
  return (
    <Widget title="Monitoring findings" icon={Bell} count={data.alerts.length || undefined}>
      <div className={s.body}>
        {data.alerts.length === 0 ? (
          <EmptyState icon={CheckCircle2} title="No monitoring findings" description="The platform hasn’t raised any calibration, drift or concentration findings for this tenant." />
        ) : (
          <div className={s.alerts}>
            {data.alerts.map((a) => (
              <div className={s.alert} key={a.id}>
                <span className={s.alertIcon} data-tone={SEVERITY_META[a.severity].tone} aria-label={SEVERITY_META[a.severity].label}>
                  {a.severity === "critical" ? <AlertTriangle aria-hidden strokeWidth={2} /> : a.severity === "warning" ? <AlertTriangle aria-hidden strokeWidth={2} /> : <Info aria-hidden strokeWidth={2} />}
                </span>
                <div className={s.alertMain}>
                  <div className={s.alertHead}>
                    <span className={s.alertTitle}>{a.alert_label}</span>
                    <StatusPill tone={SEVERITY_META[a.severity].tone} dot>{SEVERITY_META[a.severity].label}</StatusPill>
                  </div>
                  <span className={s.alertDetail}>{a.detail}</span>
                  <span className={s.alertMetric}>{a.metric}: <strong>{a.value < 1 ? percent(a.value, 1) : a.value}</strong> · threshold {a.threshold < 1 ? percent(a.threshold, 1) : a.threshold} · as of {shortDate(a.as_of)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Widget>
  );
}

function LabelsTab({ data }: { data: OversightData }) {
  const d = data.labelDistribution;
  const total = d.good + d.bad + d.indeterminate + d.censored || 1;
  const segs = [
    { key: "good", label: "Good", value: d.good, color: "var(--positive-solid)" },
    { key: "bad", label: "Bad", value: d.bad, color: "var(--critical-solid)" },
    { key: "indeterminate", label: "Indeterminate", value: d.indeterminate, color: "var(--caution-solid)" },
    { key: "censored", label: "Censored (immature)", value: d.censored, color: "var(--neutral-solid)" },
  ];
  return (
    <div className={s.grid2}>
      <Widget title="Active label definition" icon={Tag} className={s.span2}>
        <div className={s.body}>
          <div className={s.labelDef}>
            <div className={s.labelDefTop}>
              <span className={s.labelName}>{data.labelDefinition.name}</span>
              <StatusPill tone="positive" dot>v{data.labelDefinition.version} · active</StatusPill>
            </div>
            <p className={s.labelDesc}>{data.labelDefinition.description}</p>
            <span className={s.labelMeta}>Effective from {shortDate(data.labelDefinition.effective_from)} · config-not-code, versioned chain</span>
          </div>
        </div>
      </Widget>

      <Widget title="Label coverage" icon={ShieldCheck}>
        <div className={s.body}>
          <div className={s.coverageBlock}>
            <div className={s.coverageTop}>
              <span className={s.coveragePct} data-numeric>{percent(data.labelCoverage.coverage, 0)}</span>
              <span className={s.coverageMeta}>{fmtCount(data.labelCoverage.mature)} of {fmtCount(data.labelCoverage.total)} matured</span>
            </div>
            <div className={s.bigBar} role="meter" aria-valuenow={Math.round(data.labelCoverage.coverage * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Label coverage">
              <div className={s.bigBarFill} style={{ width: `${data.labelCoverage.coverage * 100}%` }} />
            </div>
            <p className={s.note}>Share of advances that have reached maturity and carry a definitive label as of {shortDate(data.labelCoverage.as_of)}.</p>
          </div>
        </div>
      </Widget>

      <Widget title="Outcome distribution" icon={Tag}>
        <div className={s.body}>
          <div className={s.distBar} role="img" aria-label={segs.map((x) => `${x.label} ${x.value}`).join(", ")}>
            {segs.filter((x) => x.value > 0).map((x) => (
              <span key={x.key} className={s.distSeg} style={{ flexGrow: x.value, flexBasis: 0, background: x.color }} title={`${x.label}: ${x.value}`} />
            ))}
          </div>
          <div className={s.distLegend}>
            {segs.map((x) => (
              <span key={x.key} className={s.distItem}>
                <span className={s.distDot} style={{ background: x.color }} aria-hidden />
                <span className={s.distLabel}>{x.label}</span>
                <span className={s.distCount} data-numeric>{fmtCount(x.value)} · {percent(x.value / total, 0)}</span>
              </span>
            ))}
          </div>
        </div>
      </Widget>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className={s.metric}><span className={s.metricLabel}>{label}</span><span className={s.metricValue} data-numeric>{value}</span></div>;
}
