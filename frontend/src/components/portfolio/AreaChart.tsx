"use client";

import s from "./charts.module.css";

interface Point { label: string; value: number; }

const VB_W = 1000, VB_H = 300, PAD_T = 12, PAD_B = 8;

/** Responsive SVG area/line chart. Strokes stay uniform via non-scaling-stroke;
    month ticks and value labels render as HTML so text never distorts. */
export function AreaChart({
  points, valueFormat, tickFormat, height = 180, caption,
}: {
  points: Point[];
  valueFormat: (n: number) => string;
  tickFormat?: (label: string) => string;
  height?: number;
  caption: string;
}) {
  const n = points.length;
  const values = points.map((p) => p.value);
  const max = Math.max(...values, 1);
  const niceMax = max * 1.12;
  const x = (i: number) => (n === 1 ? VB_W / 2 : (i / (n - 1)) * VB_W);
  const y = (v: number) => PAD_T + (1 - v / niceMax) * (VB_H - PAD_T - PAD_B);

  const line = points.map((p, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)} ${y(p.value).toFixed(1)}`).join(" ");
  const area = `${line} L ${x(n - 1).toFixed(1)} ${VB_H} L ${x(0).toFixed(1)} ${VB_H} Z`;
  const gridY = [0, 0.5, 1].map((f) => PAD_T + f * (VB_H - PAD_T - PAD_B));

  const last = points[n - 1];
  const tick = tickFormat ?? ((l) => l);
  // show ~6 ticks max to avoid crowding
  const step = Math.max(1, Math.ceil(n / 6));
  const ticks = points.map((p, i) => ({ p, i })).filter(({ i }) => i % step === 0 || i === n - 1);

  return (
    <figure className={s.figure}>
      <div className={s.areaHead}>
        <span className={s.areaMax}>Peak {valueFormat(max)}</span>
        <span className={s.areaLatest}>Latest <strong>{valueFormat(last.value)}</strong></span>
      </div>
      <div className={s.canvas} style={{ height }}>
        <svg className={s.svg} viewBox={`0 0 ${VB_W} ${VB_H}`} preserveAspectRatio="none" aria-hidden>
          <defs>
            <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" className={s.gradStop0} />
              <stop offset="100%" className={s.gradStop1} />
            </linearGradient>
          </defs>
          {gridY.map((gy, i) => (
            <line key={i} className={s.grid} x1="0" x2={VB_W} y1={gy} y2={gy} />
          ))}
          <path className={s.areaFill} d={area} />
          <path className={s.areaLine} d={line} />
        </svg>
        <span
          className={s.marker}
          style={{ left: `${(x(n - 1) / VB_W) * 100}%`, top: `${(y(last.value) / VB_H) * 100}%` }}
          aria-hidden
        />
      </div>
      <div className={s.xaxis}>
        {ticks.map(({ p, i }) => (
          <span key={i} className={s.xtick}>{tick(p.label)}</span>
        ))}
      </div>
      <table className="visually-hidden">
        <caption>{caption}</caption>
        <thead><tr><th>Period</th><th>Value</th></tr></thead>
        <tbody>
          {points.map((p) => (
            <tr key={p.label}><td>{p.label}</td><td>{valueFormat(p.value)}</td></tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
