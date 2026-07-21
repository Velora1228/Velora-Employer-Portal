/* ============================================================================
   The model-leak redaction boundary — a PURE MAPPING LAYER.

   `toEmployeeEligibility` is the ONLY bridge from the server's full
   RecommendationDetail (which carries probability_of_repayment, risk_score,
   risk_classification, confidence_level, model_version and per-factor
   explanation weights) to the employee's world.

   Design contract (kept deliberately strict):
     • Deterministic and side-effect free. No fetching, no clock, no I/O.
     • Owns NO business rules. Every decision — the eligibility verdict, the
       affordability cap, the tenure and single-active gates — is made by the
       backend (mocked by the fixtures layer) and passed in as already-decided
       facts. This module never re-derives them (no `>=` gates, no `Math.min`
       caps, no thresholds).
     • Reads ONLY safe fields from `rec`: `eligibility_result` and
       `not_eligible_reasons`. It NEVER reads `rec.explanation`,
       `rec.risk_score`, `rec.probability_of_repayment`,
       `rec.risk_classification`, `rec.confidence_level`, `rec.model_version`,
       or `rec.affordability_cap_amount` (the finished cap arrives via `facts`).
     • Its OUTPUT type structurally cannot hold a score/probability/model
       version/explanation (enforced at compile time below).

   Result: the single, independently-testable security boundary. When the live
   employee endpoint replaces the fixtures, its response swaps in unchanged
   because the decisions already came from the server.
   ========================================================================== */

import type { RecommendationDetail, PolicyVersion, Obligation } from "@/lib/types";
import type { EmployeeEligibility, EligibilityFactor } from "./types";

function summariseObligations(obligations: Obligation[]) {
  const active = obligations.filter((o) => o.status === "active");
  return {
    count: active.length,
    total_monthly_deduction: active.reduce((t, o) => t + o.monthly_deduction, 0),
    total_outstanding: active.reduce((t, o) => t + o.outstanding_balance, 0),
  };
}

/** Already-decided facts the backend supplies. The mapper consumes these; it
    does not compute them. */
export interface EligibilityFacts {
  /** the finished amount the employee may request now (server: policy ∧ affordability) */
  max_eligible_amount: number;
  /** program floor for a request (server/policy) */
  min_amount: number;
  /** single-active-advance policy gate, decided by the server */
  has_active_advance: boolean;
  /** tenure gate, decided by the server */
  tenure_met: boolean;
  /** for copy only */
  tenure_months: number;
  months_until_tenure: number;
}

export function toEmployeeEligibility(
  rec: RecommendationDetail,
  policy: PolicyVersion,
  obligations: Obligation[],
  facts: EligibilityFacts,
): EmployeeEligibility {
  const obligationsSummary = summariseObligations(obligations);

  // Verdict is the SERVER's — passed through, not recomputed. The engine's
  // eligibility_result already reflects the tenure and single-active gates.
  const isEligible = rec.eligibility_result === "eligible";

  const factors: EligibilityFactor[] = [
    {
      id: "tenure",
      label: "Your time here",
      detail: facts.tenure_met
        ? `You've been with the company long enough — advances open up after ${policy.min_tenure_months} months.`
        : `Advances become available after ${policy.min_tenure_months} months.`,
      status: facts.tenure_met ? "met" : "blocked",
    },
    {
      id: "pay",
      label: "Your pay",
      detail:
        "Advances are based on a share of your take-home pay, so repayments stay comfortable each month.",
      status: "met",
    },
    {
      id: "obligations",
      label: "What you already repay",
      detail: obligationsSummary.count > 0
        ? `You currently repay toward ${obligationsSummary.count} other ${obligationsSummary.count === 1 ? "commitment" : "commitments"}. We factor that in so you're never overstretched.`
        : "You have no other repayments on record, so your full comfort range is available.",
      status: obligationsSummary.count > 0 ? "limit" : "met",
    },
    {
      id: "program",
      label: "Program limit",
      detail: `Your employer sets the program maximum and allows up to ${policy.max_repayment_period_months} months to repay.`,
      status: "limit",
    },
  ];

  const blockers: string[] = [];
  if (facts.has_active_advance) {
    blockers.push("You have an active advance. You can request another once it's fully repaid.");
  }
  if (!facts.tenure_met) {
    const m = facts.months_until_tenure;
    blockers.push(
      `You'll be eligible once you've been here ${policy.min_tenure_months} months — about ${m} more ${m === 1 ? "month" : "months"}.`,
    );
  }
  // The server's reasons are already plain-language; surface them verbatim.
  for (const r of rec.not_eligible_reasons) blockers.push(r);

  return {
    is_eligible: isEligible,
    has_active_advance: facts.has_active_advance,
    max_eligible_amount: facts.max_eligible_amount,
    min_amount: facts.min_amount,
    term_range_months: { min: 1, max: policy.max_repayment_period_months },
    policy_limits: {
      max_advance_amount: policy.max_advance_amount,
      max_repayment_period_months: policy.max_repayment_period_months,
      max_deduction_pct_of_disposable_income: policy.max_deduction_pct_of_disposable_income,
      min_tenure_months: policy.min_tenure_months,
    },
    existing_obligations: obligationsSummary,
    factors,
    blockers,
  };
}

/* Compile-time guarantee: the sanitized output must never structurally admit a
   sensitive field. If someone widens EmployeeEligibility to include one of
   these, this stops compiling. */
type _ForbiddenKeys =
  | "risk_score" | "probability_of_repayment" | "risk_classification"
  | "confidence_level" | "model_version" | "explanation";
type _AssertNoLeak = Extract<keyof EmployeeEligibility, _ForbiddenKeys> extends never ? true : never;
const _noLeak: _AssertNoLeak = true;
void _noLeak;
