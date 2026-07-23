/* Single source of the platform-attention verdict, shared by BOTH the Operations
   page banner and the overview dashboard's Operations summary tile — so the same
   state always uses the same words ("All clear" / "Needs attention"). */

import type { OutcomeAlert } from "./api";

export type AttentionTone = "positive" | "caution" | "critical";

export interface Attention {
  headline: string; // "All clear" | "Needs attention"
  tone: AttentionTone;
  detail: string; // secondary line: "no open alerts" | "1 critical · 2 warnings" | "3 open alerts"
}

export function platformAttention(alerts: OutcomeAlert[]): Attention {
  const n = alerts.length;
  if (n === 0) return { headline: "All clear", tone: "positive", detail: "no open alerts" };
  const crit = alerts.filter((a) => a.severity === "critical").length;
  const warn = alerts.filter((a) => a.severity === "warning").length;
  const parts: string[] = [];
  if (crit) parts.push(`${crit} critical`);
  if (warn) parts.push(`${warn} warning${warn > 1 ? "s" : ""}`);
  const detail = parts.length ? parts.join(" · ") : `${n} open alert${n > 1 ? "s" : ""}`;
  return { headline: "Needs attention", tone: crit > 0 ? "critical" : "caution", detail };
}
