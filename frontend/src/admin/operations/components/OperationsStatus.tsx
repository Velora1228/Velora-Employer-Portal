"use client";

import { CheckCircle2, AlertTriangle, ShieldAlert, HelpCircle } from "lucide-react";
import { humanizeKey } from "@/admin/shared";
import { useAlerts, useLabelCoverage, type LabelCoverage } from "../api";
import { platformAttention } from "../status";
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
  const att = platformAttention(list);
  const Icon = att.tone === "positive" ? CheckCircle2 : att.tone === "critical" ? ShieldAlert : AlertTriangle;
  const cov: LabelCoverage | undefined = coverage.data;
  const covUnavailable = coverage.isError;
  const lastEvaluated = [list[0]?.as_of, cov?.as_of].filter(Boolean).sort().reverse()[0] ?? null;

  return (
    <>
      {/* Verdict — the answer to the operator's one question */}
      <div className={s.hero} data-tone={att.tone} role="status">
        <Icon aria-hidden className={s.heroIcon} />
        <div>
          <p className={s.heroTitle}>{att.headline}</p>
          {att.detail && <p className={s.heroSub}>{att.detail}</p>}
        </div>
      </div>

      {/* Concise health indicators */}
      <div className={s.tiles}>
        <Tile label="Monitoring" value={att.headline} tone={att.tone} />
        <Tile label="Open alerts" value={String(list.length)} tone={list.length ? att.tone : "positive"} />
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
                    <span className={s.alertType}>{humanizeKey(a.alert_type)}</span>
                    {a.metric && (
                      <span className={s.alertMetric}>
                        {humanizeKey(a.metric)}{a.value != null ? ` = ${a.value}` : ""}{a.threshold != null ? ` (threshold ${a.threshold})` : ""}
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
