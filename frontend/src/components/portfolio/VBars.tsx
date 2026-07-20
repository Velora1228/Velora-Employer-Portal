"use client";

import type { StatusTone } from "@/lib/format";
import s from "./charts.module.css";

interface Bar { label: string; value: number; }

const TONE_VAR: Record<StatusTone, string> = {
  positive: "var(--positive-solid)",
  caution: "var(--caution-solid)",
  critical: "var(--critical-solid)",
  info: "var(--info-solid)",
  neutral: "var(--neutral-solid)",
  brand: "var(--brand)",
};

/** Vertical bar series (e.g. monthly defaults). */
export function VBars({
  bars, tone = "brand", height = 120, valueFormat, tickFormat, caption,
}: {
  bars: Bar[];
  tone?: StatusTone;
  height?: number;
  valueFormat: (n: number) => string;
  tickFormat?: (l: string) => string;
  caption: string;
}) {
  const max = Math.max(...bars.map((b) => b.value), 1);
  const tick = tickFormat ?? ((l) => l);
  const step = Math.max(1, Math.ceil(bars.length / 6));

  return (
    <figure className={s.figure}>
      <div className={s.vbars} style={{ height }}>
        {bars.map((b, i) => (
          <div className={s.vbarCol} key={b.label} title={`${b.label}: ${valueFormat(b.value)}`}>
            <div className={s.vbarTrack} style={{ height: "100%" }}>
              <div
                className={s.vbar}
                style={{ height: `${(b.value / max) * 100}%`, ["--bar" as string]: TONE_VAR[tone] }}
              />
            </div>
            <span className={s.vbarLabel}>{i % step === 0 || i === bars.length - 1 ? tick(b.label) : " "}</span>
          </div>
        ))}
      </div>
      <table className="visually-hidden">
        <caption>{caption}</caption>
        <thead><tr><th>Period</th><th>Value</th></tr></thead>
        <tbody>{bars.map((b) => <tr key={b.label}><td>{b.label}</td><td>{valueFormat(b.value)}</td></tr>)}</tbody>
      </table>
    </figure>
  );
}
