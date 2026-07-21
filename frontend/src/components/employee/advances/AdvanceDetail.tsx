"use client";

import {
  HandCoins, CalendarClock, Receipt, CircleCheck, TriangleAlert, Landmark, Check, Gift, ChevronRight,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { StatusPill } from "@/components/ui/StatusPill";
import { currency, shortDate, dayMonth } from "@/lib/format";
import { CURRENCY, LOCALE } from "@/lib/employee/fixtures";
import { ADVANCE_STATUS_META, DEDUCTION_META } from "@/lib/employee/labels";
import type { EmployeeAdvanceView, PayrollDeduction, EmployeeLedgerEntry } from "@/lib/employee/types";
import s from "./advances.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

function ScheduleTable({ schedule, nextDue }: { schedule: PayrollDeduction[]; nextDue: string | null }) {
  return (
    <div className={s.schedWrap}>
      <table className={s.schedTable}>
        <thead>
          <tr>
            <th scope="col">#</th>
            <th scope="col">Deduction date</th>
            <th scope="col" className="num">Amount</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {schedule.map((d) => {
            const meta = DEDUCTION_META[d.status];
            const isNext = d.due_date === nextDue && d.status === "scheduled";
            return (
              <tr key={d.number} data-next={isNext || undefined}>
                <td data-numeric>{d.number}</td>
                <td>
                  {shortDate(d.due_date, LOCALE)}
                  {isNext && <span className={s.nextTag}>Next</span>}
                </td>
                <td className="num" data-numeric>{fmt(d.amount)}</td>
                <td><StatusPill tone={meta.tone} dot>{meta.label}</StatusPill></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function History({ ledger }: { ledger: EmployeeLedgerEntry[] }) {
  const rows = [...ledger].reverse(); // newest first
  const icon = (kind: EmployeeLedgerEntry["kind"]) =>
    kind === "disbursement" ? <Landmark aria-hidden /> : kind === "waiver" ? <Gift aria-hidden /> : <Check aria-hidden />;
  return (
    <div className={s.hist}>
      {rows.map((e) => (
        <div key={e.id} className={s.histItem}>
          <span className={s.histIcon} data-kind={e.kind} aria-hidden>{icon(e.kind)}</span>
          <span className={s.histBody}>
            <span className={s.histLabel}>{e.label}</span>
            <span className={s.histDate}>{shortDate(e.date, LOCALE)}</span>
          </span>
          <span className={s.histAmt} data-kind={e.kind}>{e.kind === "waiver" ? `${fmt(e.amount)} cleared` : fmt(e.amount)}</span>
        </div>
      ))}
    </div>
  );
}

export function AdvanceDetail({
  advance, variant, onMessageHr,
}: { advance: EmployeeAdvanceView; variant: "active" | "past"; onMessageHr: () => void }) {
  const meta = ADVANCE_STATUS_META[advance.status];
  const progress = advance.principal > 0 ? advance.amount_repaid / advance.principal : 0;
  const missed = advance.status === "payment_missed";
  const remaining = advance.installments_total - advance.installments_paid;
  const hasWaiver = advance.ledger.some((e) => e.kind === "waiver");
  const pill = <StatusPill tone={meta.tone} dot>{meta.label}</StatusPill>;

  if (variant === "past") {
    return (
      <Widget title={advance.purpose} icon={HandCoins} headerExtra={pill}>
        <div className={s.pastSummary}>
          <span className={s.repaid} data-numeric>{fmt(advance.amount_repaid)}<span className={s.of}> repaid of {fmt(advance.principal)}</span></span>
          <span className={s.pastMeta}>{advance.term_months} months · disbursed {shortDate(advance.disbursed_at, LOCALE)}</span>
        </div>
        {hasWaiver && (
          <p className={s.histNote}><Gift aria-hidden /> Part of this balance was waived by your employer — you didn’t need to repay it.</p>
        )}
        <details className={s.disclosure}>
          <summary><ChevronRight aria-hidden /> View schedule &amp; payments</summary>
          <div className={s.disclosureBody}>
            <ScheduleTable schedule={advance.schedule} nextDue={null} />
            <h3 className={s.subHead}><Receipt aria-hidden /> Payment history</h3>
            <History ledger={advance.ledger} />
          </div>
        </details>
      </Widget>
    );
  }

  return (
    <Widget title={advance.purpose} icon={HandCoins} headerExtra={pill}>
      <div className={s.amounts}>
        <span className={s.repaid} data-numeric>{fmt(advance.amount_repaid)}</span>
        <span className={s.of}>of {fmt(advance.principal)} repaid</span>
      </div>
      <div className={s.meter} role="meter" aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Repayment progress">
        <span className={s.meterFill} data-tone={missed ? "caution" : undefined} style={{ width: `${Math.max(4, Math.round(progress * 100))}%` }} />
      </div>
      <p className={s.caption}>
        {advance.installments_paid} of {advance.installments_total} repayments made
        {advance.next_due_date && advance.next_amount != null && !missed ? ` · next ${fmt(advance.next_amount)} on ${shortDate(advance.next_due_date, LOCALE)}` : ""}
      </p>

      <div className={s.grid}>
        <Metric label="Outstanding" value={fmt(advance.outstanding)} />
        <Metric label="Repayments left" value={`${remaining} of ${advance.installments_total}`} />
        <Metric label="Next deduction" value={advance.next_due_date && advance.next_amount != null ? `${fmt(advance.next_amount)} · ${dayMonth(advance.next_due_date, LOCALE)}` : "—"} muted={!advance.next_due_date} />
        <Metric label="Disbursed to" value={`•••• ${advance.disbursed_to_last4}`} muted />
      </div>

      {missed ? (
        <div className={s.missed}>
          <TriangleAlert aria-hidden />
          <span>
            <strong>A deduction didn’t go through</strong>
            This can happen if your pay changed. There’s nothing you need to fix right now — we’ll try again on your next payday. If something’s changed, <button className={s.linkBtn} onClick={onMessageHr}>message your HR team</button>.
          </span>
        </div>
      ) : (
        <div className={s.reassure}>
          <CircleCheck aria-hidden />
          <span>Repayments are taken automatically from your pay each payday. There’s nothing you need to do.</span>
        </div>
      )}

      <h3 className={s.subHead} id="schedule"><CalendarClock aria-hidden /> Your payroll deductions</h3>
      <ScheduleTable schedule={advance.schedule} nextDue={advance.next_due_date} />

      <h3 className={s.subHead}><Receipt aria-hidden /> Payment history</h3>
      <History ledger={advance.ledger} />
    </Widget>
  );
}

function Metric({ label, value, muted }: { label: string; value: string; muted?: boolean }) {
  return (
    <div className={s.metric}>
      <span className={s.metricLabel}>{label}</span>
      <span className={s.metricValue} data-muted={muted || undefined} data-numeric>{value}</span>
    </div>
  );
}
