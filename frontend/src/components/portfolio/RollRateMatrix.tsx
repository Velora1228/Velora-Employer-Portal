"use client";

import { DELINQUENCY_ORDER, type DelinquencyState, type RollRate } from "@/lib/types";
import { DELINQUENCY_META } from "@/lib/format";
import s from "./charts.module.css";

function direction(from: DelinquencyState, to: DelinquencyState): "worse" | "better" | "same" {
  if (from === to) return "same";
  if (to === "settled") return "better";
  if (to === "written_off") return "worse";
  const r = (st: DelinquencyState) => DELINQUENCY_ORDER.indexOf(st);
  return r(to) > r(from) ? "worse" : "better";
}
const TONE: Record<"worse" | "better" | "same", string> = {
  worse: "var(--critical-solid)",
  better: "var(--positive-solid)",
  same: "var(--neutral-solid)",
};

export function RollRateMatrix({ rows }: { rows: RollRate[] }) {
  const present = new Set<DelinquencyState>();
  rows.forEach((r) => { present.add(r.from_state); present.add(r.to_state); });
  const froms = DELINQUENCY_ORDER.filter((st) => rows.some((r) => r.from_state === st));
  const tos = DELINQUENCY_ORDER.filter((st) => present.has(st));
  const map = new Map<string, number>();
  rows.forEach((r) => map.set(`${r.from_state}|${r.to_state}`, r.count));
  const max = Math.max(...rows.map((r) => r.count), 1);

  return (
    <div className={s.matrixScroll}>
      <table className={s.matrix}>
        <caption>Advance counts transitioning from their start state (rows) to their end state (columns) over the period.</caption>
        <thead>
          <tr>
            <th scope="col" className={s.corner}>From ╲ To</th>
            {tos.map((st) => (
              <th key={st} scope="col">{DELINQUENCY_META[st].short}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {froms.map((f) => (
            <tr key={f}>
              <th scope="row">{DELINQUENCY_META[f].short}</th>
              {tos.map((t) => {
                const count = map.get(`${f}|${t}`);
                if (!count) return <td key={t} className={`${s.cell} ${s.cellEmpty}`}>·</td>;
                const dir = direction(f, t);
                const pct = 14 + Math.round((count / max) * 46);
                return (
                  <td
                    key={t}
                    className={s.cell}
                    style={{ ["--cell-bg" as string]: `color-mix(in oklch, ${TONE[dir]} ${pct}%, transparent)` }}
                  >
                    {count}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <div className={s.matrixLegend}>
        <span><span className={s.legendSwatch} style={{ background: "var(--positive-solid)" }} /> Improved / cured</span>
        <span><span className={s.legendSwatch} style={{ background: "var(--neutral-solid)" }} /> Held</span>
        <span><span className={s.legendSwatch} style={{ background: "var(--critical-solid)" }} /> Worsened</span>
      </div>
    </div>
  );
}
