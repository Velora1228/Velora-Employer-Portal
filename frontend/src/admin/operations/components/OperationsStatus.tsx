"use client";

import { CheckCircle2, AlertTriangle, ShieldAlert, HelpCircle } from "lucide-react";
import { useAlerts, useLabelCoverage, type OutcomeAlert, type LabelCoverage } from "../api";
import s from "./OperationsStatus.module.css";

type Tone = "positive" | "caution" | "critical" | "info" | "neutral";

const SEV: Record<string, { label: string; tone: Tone; rank: number }> = {
  critical: { label: "Critical", tone: "critical", rank: 3 },
  warning: { label: "Warning", tone: "caution", rank: 2 },
  info: { label: "Info", tone: "info", rank: 1 },
};
const sev = (x: string) => SEV[x] ?? { label: x, tone: "neutral" as Tone, rank: 0 };

function fmtDate(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "—";
}

/* The answer to "does the platform need attention right now?" — derived from
   the monitoring alerts (worst severity drives the tone). */
function verdict(alerts: OutcomeAlert[]): { tone: Tone; title: string; sub: string; icon: typeof CheckCircle2 } {
  if (alerts.length === 0) {
    return { tone: "positive", title: "No attention needed", sub: "All monitoring checks are clear.", icon: CheckCircle2 };
  }
  const crit = alerts.filter((a) => sev(a.severity).tone === "critical").length;
  const warn = alerts.filter((a) => sev(a.severity).tone === "caution").length;
  const n = alerts.length;
  if (crit > 0) {
    return { tone: "critical", title: `${n} alert${n > 1 ? "s" : ""} need attention`, sub: `${crit} critical.`, icon: ShieldAlert };
  }
  return { tone: "caution", title: `${n} alert${n > 1 ? "s" : ""} to review`, sub: warn ? `${warn} warning${warn > 1 ? "s" : ""}.` : "", icon: AlertTriangle };
}

function Tile({ label, value, tone, hint }: { label: string; value: string; tone?: Tone; hint?: string }) {
  return (
    <div className={s.tile} data-tone={tone}>
      <span className={s.tileLabel}>{label}</span>
      <span className={s.tileValue}>{value}</span>
      {hint && <span className={s.tileHint}>{hint}</span>}
    </div>
  );
}

export function OperationsStatus() {
  const alerts = useAlerts();
  const coverage = useLabelCoverage();

  // Header/verdict is driven by the alerts read.
  if (alerts.isLoading) {
    return <div className={s.hero} data-tone="neutral"><span className={s.heroTitle}>Checking platform status…</span></div>;
  }
  if (alerts.isError) {
    return (
      <div className={s.hero} data-tone="neutral">
        <HelpCircle aria-hidden className={s.heroIcon} />
        <div>
          <p className={s.heroTitle}>Couldn’t check monitoring status</p>
          <p className={s.heroSub}>
            The request failed.{" "}
            <button className={s.retry} onClick={() => alerts.refetch()}>Try again</button>
          </p>
        </div>
      </div>
    );
  }

  const list = alerts.data ?? [];
  const v = verdict(list);
  const Icon = v.icon;
  const cov: LabelCoverage | undefined = coverage.data;
  const covUnavailable = coverage.isError;
  const lastEvaluated = [list[0]?.as_of, cov?.as_of].filter(Boolean).sort().reverse()[0] ?? null;

  return (
    <>
      {/* Verdict — the answer to the operator's one question */}
      <div className={s.hero} data-tone={v.tone} role="status">
        <Icon aria-hidden className={s.heroIcon} />
        <div>
          <p className={s.heroTitle}>{v.title}</p>
          {v.sub && <p className={s.heroSub}>{v.sub}</p>}
        </div>
      </div>

      {/* Concise health indicators */}
      <div className={s.tiles}>
        <Tile label="Monitoring" value={list.length === 0 ? "Clear" : "Needs attention"} tone={v.tone} />
        <Tile label="Open alerts" value={String(list.length)} tone={list.length ? v.tone : "positive"} />
        <Tile
          label="Label pipeline"
          value={covUnavailable ? "Unavailable" : coverage.isLoading ? "…" : cov && cov.trainable > 0 ? "Producing" : "No labels yet"}
          tone={covUnavailable ? "neutral" : cov && cov.trainable > 0 ? "positive" : "neutral"}
        />
        <Tile
          label="Label coverage"
          value={covUnavailable || coverage.isLoading ? "—" : cov ? `${cov.mature} mature · ${cov.trainable} trainable` : "—"}
        />
        <Tile label="Last evaluated" value={fmtDate(lastEvaluated)} hint="from latest alert / coverage" />
      </div>

      {/* Detail: alerts */}
      <section className={s.section}>
        <h2 className={s.sectionTitle}>Monitoring alerts</h2>
        {list.length === 0 ? (
          <p className={s.empty}>No open monitoring alerts.</p>
        ) : (
          <ul className={s.alertList}>
            {list.map((a) => {
              const m = sev(a.severity);
              return (
                <li key={a.id} className={s.alertRow}>
                  <span className={s.badge} data-tone={m.tone}>{m.label}</span>
                  <span className={s.alertMain}>
                    <span className={s.alertType}>{a.alert_type}</span>
                    {a.metric && (
                      <span className={s.alertMetric}>
                        {a.metric}{a.value != null ? ` = ${a.value}` : ""}{a.threshold != null ? ` (threshold ${a.threshold})` : ""}
                      </span>
                    )}
                  </span>
                  <span className={s.alertDate}>{fmtDate(a.as_of)}</span>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* Detail: label coverage */}
      <section className={s.section}>
        <h2 className={s.sectionTitle}>Outcome-label coverage</h2>
        {coverage.isLoading ? (
          <p className={s.empty}>Loading coverage…</p>
        ) : covUnavailable ? (
          <p className={s.empty}>
            Coverage is unavailable — no active label definition yet.{" "}
            <button className={s.retry} onClick={() => coverage.refetch()}>Retry</button>
          </p>
        ) : cov && cov.mature + cov.good + cov.bad + cov.indeterminate + cov.censored > 0 ? (
          <>
            <p className={s.covMeta}>Definition v{cov.definition_version} · as of {fmtDate(cov.as_of)}</p>
            <div className={s.covGrid}>
              <Tile label="Good" value={String(cov.good)} />
              <Tile label="Bad" value={String(cov.bad)} />
              <Tile label="Indeterminate" value={String(cov.indeterminate)} />
              <Tile label="Censored" value={String(cov.censored)} />
              <Tile label="Mature" value={String(cov.mature)} />
              <Tile label="Trainable" value={String(cov.trainable)} />
            </div>
          </>
        ) : (
          <p className={s.empty}>No outcome labels generated yet — coverage appears once advances mature.</p>
        )}
      </section>
    </>
  );
}
