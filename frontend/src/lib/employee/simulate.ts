/* ============================================================================
   The advance-repayment simulator — one source of truth for the deduction,
   schedule and affordability maths shared by the Explore simulator, the
   request wizard's live preview, the dashboard Financial Snapshot, and future
   backend integrations.

   `simulate()` returns a SINGLE `SimulationResult` contract. Every consumer
   reads from that one object, so the deduction/schedule/take-home numbers are
   computed once and never re-derived per screen.

   A salary advance is NOT a loan: there is no interest. The principal is repaid
   in equal payroll deductions over the chosen number of months, with any
   rounding remainder folded into the final deduction so the totals reconcile
   exactly to the amount advanced.

   This module is PURELY COMPUTATIONAL. It embeds no policy limits and no
   business rules — every constraint (caps, comfort ceilings, allowed terms) is
   supplied by the caller from policy/eligibility inputs, so backend policy
   changes never require touching the maths here. It returns numbers only;
   currency/percent formatting stays in the UI (`@/lib/format`). Affordability
   *classification* (what counts as "stretched") lives in `affordability.ts`.
   ========================================================================== */

export interface SimulateInput {
  amount: number;
  termMonths: number;
  /** monthly take-home pay */
  netMonthly: number;
  /** total monthly deductions already committed to other obligations */
  existingMonthlyDeductions: number;
  /** ISO date (YYYY-MM-DD) of the first payroll deduction */
  firstDeductionDate: string;
}

export interface SimulatedDeduction {
  number: number;
  due_date: string; // ISO date
  amount: number;
}

/** The single contract every consumer reads from. Numbers only. */
export interface SimulationResult {
  // ---- inputs echoed back so consumers share one object -------------------
  amount: number;
  termMonths: number;
  netMonthly: number;
  existingMonthlyDeductions: number;
  // ---- schedule -----------------------------------------------------------
  schedule: SimulatedDeduction[];
  firstDeductionDate: string;
  finalDeductionDate: string;
  // ---- repayment ----------------------------------------------------------
  /** the regular monthly payroll deduction */
  perDeduction: number;
  /** the final deduction (differs from perDeduction only when rounding remains) */
  lastDeduction: number;
  /** equals `amount` — no interest is ever added */
  totalRepayable: number;
  // ---- affordability (derived numbers, no thresholds) ---------------------
  /** this advance's deduction + existing obligations, per month */
  totalCommittedMonthly: number;
  /** take-home pay left each month after all committed deductions */
  takeHomeAfter: number;
  /** takeHomeAfter / netMonthly, 0..1 */
  takeHomePct: number;
  /** totalCommittedMonthly / netMonthly, 0..1 */
  deductionPctOfNet: number;
  /** this advance's deduction alone / netMonthly, 0..1 */
  thisDeductionPctOfNet: number;
}

/** Add `n` whole months to an ISO date, clamping to the month's last day
    (so a payday of the 31st becomes the 30th/28th where needed). Pure and
    deterministic — no `Date.now()`, safe for SSR. */
export function addMonths(isoDate: string, n: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const base = new Date(Date.UTC(y, (m - 1) + n, 1));
  const year = base.getUTCFullYear();
  const month = base.getUTCMonth();
  const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const day = Math.min(d, lastDay);
  return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

export function simulate(input: SimulateInput): SimulationResult {
  const amount = Math.max(0, Math.round(input.amount));
  const termMonths = Math.max(1, Math.round(input.termMonths));

  // Equal deductions in whole currency units; last one absorbs the remainder.
  const base = Math.floor(amount / termMonths);
  const remainder = amount - base * termMonths;

  const schedule: SimulatedDeduction[] = [];
  for (let i = 0; i < termMonths; i++) {
    const isLast = i === termMonths - 1;
    schedule.push({
      number: i + 1,
      due_date: addMonths(input.firstDeductionDate, i),
      amount: isLast ? base + remainder : base,
    });
  }

  const perDeduction = base;
  const lastDeduction = base + remainder;
  const totalCommittedMonthly = perDeduction + input.existingMonthlyDeductions;
  const takeHomeAfter = input.netMonthly - totalCommittedMonthly;

  return {
    amount,
    termMonths,
    netMonthly: input.netMonthly,
    existingMonthlyDeductions: input.existingMonthlyDeductions,
    schedule,
    firstDeductionDate: schedule[0]?.due_date ?? input.firstDeductionDate,
    finalDeductionDate: schedule[schedule.length - 1]?.due_date ?? input.firstDeductionDate,
    perDeduction,
    lastDeduction,
    totalRepayable: amount,
    totalCommittedMonthly,
    takeHomeAfter,
    takeHomePct: input.netMonthly > 0 ? takeHomeAfter / input.netMonthly : 0,
    deductionPctOfNet: input.netMonthly > 0 ? totalCommittedMonthly / input.netMonthly : 0,
    thisDeductionPctOfNet: input.netMonthly > 0 ? perDeduction / input.netMonthly : 0,
  };
}
