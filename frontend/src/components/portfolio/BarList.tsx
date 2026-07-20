"use client";

import type { StatusTone } from "@/lib/format";
import s from "./charts.module.css";

const TONE_VAR: Record<StatusTone, string> = {
  positive: "var(--positive-solid)",
  caution: "var(--caution-solid)",
  critical: "var(--critical-solid)",
  info: "var(--info-solid)",
  neutral: "var(--neutral-solid)",
  brand: "var(--brand)",
};

export interface BarItem {
  id: string;
  label: string;
  /** numeric value driving bar width (relative to the list max) */
  value: number;
  valueLabel: string;
  sub?: string;
  tone?: StatusTone;
  /** when set, render this note instead of a bar (e.g. immature cohort) */
  nullNote?: string;
}

/** Horizontal labeled bars. Bar widths are relative to the list max unless
    `maxValue` is provided (e.g. a rate scale where 100% is the reference). */
export function BarList({ items, maxValue }: { items: BarItem[]; maxValue?: number }) {
  const max = maxValue ?? Math.max(...items.map((i) => i.value), 1);
  return (
    <div className={s.barList}>
      {items.map((it) => (
        <div className={s.barRow} key={it.id}>
          <span className={s.barLabel}>{it.label}</span>
          <span className={s.barValue}>
            {it.valueLabel}
            {it.sub && <span className={s.barSub}> · {it.sub}</span>}
          </span>
          {it.nullNote ? (
            <span className={s.barNull}>{it.nullNote}</span>
          ) : (
            <div className={s.barTrackRow}>
              <div
                className={s.barFill}
                style={{ width: `${Math.min(100, (it.value / max) * 100)}%`, ["--bar" as string]: TONE_VAR[it.tone ?? "brand"] }}
              />
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
