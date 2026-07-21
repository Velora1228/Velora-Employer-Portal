"use client";

import { CircleCheck, Info, TriangleAlert } from "lucide-react";
import { simulate, type SimulationResult } from "@/lib/employee/simulate";
import { classifyDeduction, AFFORDABILITY_META, type AffordabilityBand } from "@/lib/employee/affordability";
import { currency, dayMonth } from "@/lib/format";
import { CURRENCY, LOCALE } from "@/lib/employee/fixtures";
import type { RequestContext } from "@/lib/employee/types";
import s from "./request.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

/* Preset repayment periods, filtered to the program's allowed range. */
export function termOptions(maxTerm: number): number[] {
  const presets = [3, 6, 9, 12].filter((t) => t >= 1 && t <= maxTerm);
  return presets.length ? presets : [Math.max(1, maxTerm)];
}

/** Run the shared engine for the current amount/term against the context. */
export function runSimulation(ctx: RequestContext, amount: number, term: number): SimulationResult {
  return simulate({
    amount,
    termMonths: term,
    netMonthly: ctx.employee.net_monthly,
    existingMonthlyDeductions: ctx.eligibility.existing_obligations.total_monthly_deduction,
    firstDeductionDate: ctx.employee.next_payday,
  });
}

export function bandOf(ctx: RequestContext, sim: SimulationResult): AffordabilityBand {
  return classifyDeduction(sim.deductionPctOfNet, ctx.eligibility.policy_limits.max_deduction_pct_of_disposable_income);
}

/** Informational pre-submission warnings — they inform, never block. */
export function simWarnings(ctx: RequestContext, sim: SimulationResult): { tone: "caution" | "info"; text: string }[] {
  const out: { tone: "caution" | "info"; text: string }[] = [];
  const band = bandOf(ctx, sim);
  const atCeiling = sim.amount >= ctx.eligibility.max_eligible_amount && ctx.eligibility.max_eligible_amount > 0;
  const canLengthen = sim.termMonths < ctx.eligibility.term_range_months.max;

  if (band === "tight") {
    out.push({
      tone: "caution",
      text: canLengthen
        ? "This repayment is a large share of your pay. A longer repayment period would leave you with more each month."
        : "This repayment is a large share of your pay. A smaller amount would leave you with more each month.",
    });
  }
  if (atCeiling) {
    out.push({ tone: "info", text: "You’re requesting the most you can right now. There’s no need to take the maximum — borrow only what you need." });
  }
  return out;
}

/* ---- Amount control (slider bound to a numeric field) -------------------- */

export function AmountControl({
  value, min, max, step = 50, onChange,
}: { value: number; min: number; max: number; step?: number; onChange: (v: number) => void }) {
  const clamp = (v: number) => Math.min(max, Math.max(min, Math.round(v / step) * step));
  return (
    <div className={s.control}>
      <span className={s.controlLabel}>How much would you like?</span>
      <div className={s.amountRow}>
        <span className={s.amountField}>
          <span className={s.prefix} aria-hidden>$</span>
          <input
            className={s.numInput}
            type="number"
            inputMode="numeric"
            min={min}
            max={max}
            step={step}
            value={value}
            aria-label="Advance amount in dollars"
            onChange={(e) => onChange(clamp(Number(e.target.value) || 0))}
          />
        </span>
        <input
          className={s.range}
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          aria-label="Advance amount"
          aria-valuetext={fmt(value)}
          onChange={(e) => onChange(clamp(Number(e.target.value)))}
        />
      </div>
      <div className={s.rangeScale}>
        <span>{fmt(min)}</span>
        <span>up to {fmt(max)}</span>
      </div>
    </div>
  );
}

/* ---- Term control (preset segmented) ------------------------------------- */

export function TermControl({
  value, options, perDeductionFor, onChange,
}: { value: number; options: number[]; perDeductionFor: (t: number) => number; onChange: (t: number) => void }) {
  return (
    <div className={s.control}>
      <span className={s.controlLabel}>Over how long?</span>
      <div className={s.segment} role="group" aria-label="Repayment period in months">
        {options.map((t) => (
          <button
            key={t}
            type="button"
            className={s.segBtn}
            aria-pressed={value === t}
            onClick={() => onChange(t)}
          >
            {t} mo
            <span className={s.segSub} data-numeric>{fmt(perDeductionFor(t))}/mo</span>
          </button>
        ))}
      </div>
      <span className={s.controlHint}>A longer period means a smaller amount each payday.</span>
    </div>
  );
}

/* ---- Mini schedule ------------------------------------------------------- */

export function MiniSchedule({ sim }: { sim: SimulationResult }) {
  const rows = sim.schedule;
  const compact = rows.length > 6;
  const shown = compact ? [rows[0], rows[1], rows[2]] : rows;
  return (
    <div className={s.schedule}>
      <p className={s.scheduleHead}>Your payroll deductions</p>
      <div className={s.schedList}>
        {shown.map((d) => (
          <div key={d.number} className={s.schedItem}>
            <span className={s.schedNum} data-numeric>{d.number}</span>
            <span className={s.schedDate}>{dayMonth(d.due_date, LOCALE)}</span>
            <span className={s.schedAmt} data-numeric>{fmt(d.amount)}</span>
          </div>
        ))}
        {compact && (
          <>
            <div className={s.schedMore}>· · ·</div>
            <div className={s.schedItem}>
              <span className={s.schedNum} data-numeric>{rows[rows.length - 1].number}</span>
              <span className={s.schedDate}>{dayMonth(rows[rows.length - 1].due_date, LOCALE)}</span>
              <span className={s.schedAmt} data-numeric>{fmt(rows[rows.length - 1].amount)}</span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

/* ---- The live preview (shared by Explore & the wizard) ------------------- */

export function RepaymentPreview({ ctx, sim, showSchedule = true }: { ctx: RequestContext; sim: SimulationResult; showSchedule?: boolean }) {
  const band = bandOf(ctx, sim);
  const meta = AFFORDABILITY_META[band];
  const canLengthen = sim.termMonths < ctx.eligibility.term_range_months.max;

  return (
    <div>
      <p className={s.previewLead}>Your monthly repayment</p>
      <p className={s.previewBig}>
        <span className={s.previewAmount} data-numeric>{fmt(sim.perDeduction)}</span>
        <span className={s.previewUnit}>/ month</span>
      </p>
      <p className={s.previewMeta}>
        for {sim.termMonths} months{sim.lastDeduction !== sim.perDeduction ? ` (last payment ${fmt(sim.lastDeduction)})` : ""} · taken automatically from your pay
      </p>

      <div className={s.takeHome}>
        <p className={s.verdict}>
          <span className={s.verdictDot} data-tone={meta.tone} aria-hidden />
          {meta.headline}
        </p>
        <p className={s.verdictNote}>
          After this deduction, you’d have about <strong data-numeric>{fmt(sim.takeHomeAfter)}</strong> of your usual take-home pay each month.
          {band === "tight" && (canLengthen ? " Choosing a longer period would leave you more." : " A smaller amount would leave you more.")}
        </p>
      </div>

      {showSchedule && <MiniSchedule sim={sim} />}

      <p className={s.totalNote}>
        <CircleCheck aria-hidden />
        <span>You repay exactly what you borrow — <strong data-numeric>{fmt(sim.totalRepayable)}</strong> in total. No interest, no fees.</span>
      </p>
    </div>
  );
}

/* ---- Warnings list ------------------------------------------------------- */

export function Warnings({ items }: { items: { tone: "caution" | "info"; text: string }[] }) {
  if (items.length === 0) return null;
  return (
    <div className={s.warns}>
      {items.map((w, i) => (
        <p key={i} className={s.warn} data-tone={w.tone}>
          {w.tone === "caution" ? <TriangleAlert aria-hidden /> : <Info aria-hidden />}
          {w.text}
        </p>
      ))}
    </div>
  );
}
