"use client";

import type { DelinquencyBuckets, DelinquencyState, Tenant } from "@/lib/types";
import { DELINQUENCY_META } from "@/lib/format";
import { currency, count as fmtCount } from "@/lib/format";
import s from "./dashboard.module.css";

/** Active book only: current + DPD states. Settled / written-off are lifetime
    outcomes shown as a footnote so they don't skew the active distribution. */
const ACTIVE: DelinquencyState[] = ["current", "dpd_1_29", "dpd_30_59", "dpd_60_89", "dpd_90_plus"];
const TERMINAL: DelinquencyState[] = ["settled", "written_off"];

export function DelinquencySpine({ buckets, tenant, showHeader = true }: { buckets: DelinquencyBuckets["buckets"]; tenant: Tenant; showHeader?: boolean }) {
  const active = ACTIVE
    .map((st) => ({ st, ...(buckets[st] ?? { count: 0, outstanding: 0 }) }))
    .filter((b) => b.count > 0);
  const total = active.reduce((n, b) => n + b.count, 0);
  if (total === 0) return null;

  return (
    <div className={s.spine}>
      {showHeader && (
        <div className={s.spineHead}>
          <span className={s.spineTitle}>Delinquency distribution</span>
          <span className={s.spineTotal} data-numeric>{fmtCount(total)} active advances</span>
        </div>
      )}

      <div className={s.spineBar} role="img"
        aria-label={
          "Delinquency: " +
          active.map((b) => `${DELINQUENCY_META[b.st].label} ${b.count}`).join(", ")
        }>
        {active.map((b) => (
          <a
            key={b.st}
            href={`/advances?state=${b.st}`}
            className={`${s.segment} ${s[`segTone-${DELINQUENCY_META[b.st].tone}`]}`}
            style={{ flexGrow: b.count, flexBasis: 0 }}
            title={`${DELINQUENCY_META[b.st].label}: ${b.count} · ${currency(b.outstanding, tenant.currency, tenant.locale)}`}
            aria-label={`${DELINQUENCY_META[b.st].label}: ${b.count} advances`}
          />
        ))}
      </div>

      <div className={s.legend}>
        {active.map((b) => {
          const meta = DELINQUENCY_META[b.st];
          return (
            <a key={b.st} href={`/advances?state=${b.st}`} className={s.legendItem}>
              <span className={`${s.legendDot} ${s[`segTone-${meta.tone}`]}`} aria-hidden />
              <span className={s.legendLabel}>{meta.short}</span>
              <span className={s.legendCount} data-numeric>{b.count}</span>
              <span className={s.legendAmt} data-numeric>{currency(b.outstanding, tenant.currency, tenant.locale)}</span>
            </a>
          );
        })}
      </div>

      {TERMINAL.some((st) => (buckets[st]?.count ?? 0) > 0) && (
        <p className={s.spineTotal} style={{ paddingTop: "0.25rem" }}>
          Lifetime:{" "}
          {TERMINAL.filter((st) => (buckets[st]?.count ?? 0) > 0)
            .map((st) => `${fmtCount(buckets[st]!.count)} ${DELINQUENCY_META[st].short.toLowerCase()}`)
            .join(" · ")}
        </p>
      )}
    </div>
  );
}
