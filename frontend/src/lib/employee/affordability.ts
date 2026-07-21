/* ============================================================================
   Affordability classification — a thin, pure presentation helper.

   Consumes the policy comfort ceiling as an INPUT (never defines it) and a
   `SimulationResult`, and returns a band used for tone + a supportive nudge.
   No fetching, no policy ownership. The 0.6 split is a UI display heuristic
   for "comfortable" vs "stretched", not a program rule.
   ========================================================================== */

import type { SimulationResult } from "./simulate";
import type { StatusTone } from "@/lib/format";

export type AffordabilityBand = "comfortable" | "stretched" | "tight";

const COMFORTABLE_FRACTION_OF_CEILING = 0.6;

/** Classify a committed-deduction share (0..1) against the policy comfort
    ceiling (a 0..1 policy input). Shared by the simulator and the dashboard
    Financial Snapshot so the "how comfortable is this?" logic lives in one
    place. The ceiling is supplied by the caller; this owns no policy. */
export function classifyDeduction(deductionPctOfNet: number, comfortCeilingPct: number): AffordabilityBand {
  if (deductionPctOfNet <= comfortCeilingPct * COMFORTABLE_FRACTION_OF_CEILING) return "comfortable";
  if (deductionPctOfNet <= comfortCeilingPct) return "stretched";
  return "tight";
}

/** Classify total committed deductions against the policy comfort ceiling. */
export function affordabilityBand(sim: SimulationResult, comfortCeilingPct: number): AffordabilityBand {
  return classifyDeduction(sim.deductionPctOfNet, comfortCeilingPct);
}

export const AFFORDABILITY_META: Record<AffordabilityBand, { tone: StatusTone; headline: string }> = {
  comfortable: { tone: "positive", headline: "Comfortable" },
  stretched: { tone: "caution", headline: "Manageable" },
  tight: { tone: "critical", headline: "A big share of your pay" },
};
