"use client";

import { useState } from "react";
import {
  ArrowLeft, Landmark, CheckCircle2, Undo2, HandCoins, FileX2, Banknote,
  Lock, Hash, CalendarDays, Info,
} from "lucide-react";
import type { AdvanceServicing, Installment, LedgerEvent } from "@/lib/types";
import {
  currency, shortDate, DELINQUENCY_META, INSTALLMENT_META, LEDGER_META,
} from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { Button } from "@/components/ui/Button";
import s from "./advances.module.css";

const EVENT_ICON = {
  disbursement: Landmark, payment_posted: CheckCircle2, payment_reversed: Undo2,
  waiver: HandCoins, write_off: FileX2,
} as const;

type Action = "none" | "record" | "waive" | "writeoff";

export function AdvanceDetail({
  advance, now, canRecord, canAdjust, viewerName, onApply, onBack,
}: {
  advance: AdvanceServicing; now: Date; canRecord: boolean; canAdjust: boolean;
  viewerName: string; onApply: (a: AdvanceServicing) => void; onBack: () => void;
}) {
  const cur = (n: number) => currency(n);
  const [action, setAction] = useState<Action>("none");

  const closed = advance.delinquency_state === "settled" || advance.delinquency_state === "written_off";
  const dstate = DELINQUENCY_META[advance.delinquency_state];
  const progress = advance.principal > 0 ? advance.amount_repaid / advance.principal : 0;

  const mkEvent = (type: LedgerEvent["event_type"], amount: number, source: LedgerEvent["source"], note: string | null, reverses: string | null = null): LedgerEvent => ({
    event_id: `${advance.recommendation_id}-x${advance.ledger.length + 1}`,
    event_type: type, amount, effective_date: now.toISOString(), recorded_at: now.toISOString(),
    reverses_event_id: reverses, source, note, actor: viewerName,
  });

  const recompute = (a: AdvanceServicing): AdvanceServicing => {
    const missed = a.schedule.filter((i) => i.status === "missed").length;
    const next = a.schedule.find((i) => i.status === "scheduled" || i.status === "missed");
    let state = a.delinquency_state, dpd = a.days_past_due;
    if (a.outstanding <= 0) { state = "settled"; dpd = 0; }
    else if (missed === 0) { state = "current"; dpd = 0; }
    return { ...a, missed_installments: missed, next_due_date: a.outstanding <= 0 ? null : next?.due_date ?? null, delinquency_state: state, days_past_due: dpd, settled_at: a.outstanding <= 0 ? now.toISOString().slice(0, 10) : a.settled_at };
  };

  const recordPayment = (amount: number, note: string) => {
    const schedule = [...advance.schedule];
    const idx = schedule.findIndex((i) => i.status === "missed" || i.status === "scheduled");
    if (idx >= 0) schedule[idx] = { ...schedule[idx], status: "paid", amount_paid: schedule[idx].amount_due, paid_at: now.toISOString() };
    const next = recompute({
      ...advance, schedule,
      outstanding: Math.max(0, advance.outstanding - amount),
      amount_repaid: advance.amount_repaid + amount,
      ledger: [mkEvent("payment_posted", amount, "manual", note.trim() || "Manual payment", null), ...advance.ledger],
      worst_dpd: advance.worst_dpd, ever_defaulted: advance.ever_defaulted,
    });
    onApply(next); setAction("none");
  };
  const waive = (amount: number, reason: string) => {
    const schedule = [...advance.schedule];
    const idx = schedule.findIndex((i) => i.status === "missed" || i.status === "scheduled");
    if (idx >= 0) schedule[idx] = { ...schedule[idx], status: "waived" };
    const next = recompute({
      ...advance, schedule,
      outstanding: Math.max(0, advance.outstanding - amount),
      ledger: [mkEvent("waiver", amount, "adjustment", reason.trim() || "Balance waived", null), ...advance.ledger],
    });
    onApply(next); setAction("none");
  };
  const writeOff = (reason: string) => {
    onApply({
      ...advance, delinquency_state: "written_off", days_past_due: advance.days_past_due, next_due_date: null,
      ever_defaulted: true, outstanding: 0,
      ledger: [mkEvent("write_off", advance.outstanding, "adjustment", reason.trim() || "Written off — uncollectable", null), ...advance.ledger],
    });
    setAction("none");
  };
  const reverse = (ev: LedgerEvent) => {
    const schedule = [...advance.schedule];
    const idx = [...schedule].reverse().findIndex((i) => i.status === "paid");
    if (idx >= 0) { const realIdx = schedule.length - 1 - idx; schedule[realIdx] = { ...schedule[realIdx], status: "missed", amount_paid: 0, paid_at: null }; }
    const next = recompute({
      ...advance, schedule,
      outstanding: advance.outstanding + ev.amount,
      amount_repaid: Math.max(0, advance.amount_repaid - ev.amount),
      ledger: [mkEvent("payment_reversed", ev.amount, "adjustment", "Reversal of prior payment", ev.event_id), ...advance.ledger],
    });
    // reversal can re-open delinquency
    const missed = next.schedule.filter((i) => i.status === "missed").length;
    onApply({ ...next, missed_installments: missed, delinquency_state: missed > 0 ? "dpd_1_29" : next.delinquency_state, days_past_due: missed > 0 ? Math.max(1, next.days_past_due) : next.days_past_due });
  };

  return (
    <div className={s.detail}>
      <button className={s.back} onClick={onBack}><ArrowLeft aria-hidden /> Back to advances</button>

      <div className={s.dHead}>
        <div className={s.dTitleRow}>
          <h2 className={s.dTitle}>{advance.employee_name}</h2>
          <div className={s.dBadges}>
            {advance.first_payment_default && <StatusPill tone="critical">First-payment default</StatusPill>}
            {advance.ever_defaulted && advance.delinquency_state !== "written_off" && <StatusPill tone="caution">Ever defaulted</StatusPill>}
            <StatusPill tone={dstate.tone} dot>{dstate.label}{advance.days_past_due > 0 ? ` · ${advance.days_past_due} DPD` : ""}</StatusPill>
          </div>
        </div>
        <p className={s.dMeta}>{advance.employee_external_id} · {advance.department} · {advance.purpose}</p>
        <p className={s.dMeta}>Principal <strong>{cur(advance.principal)}</strong> · {advance.term_months}-month term · disbursed {shortDate(advance.disbursed_at)}</p>
      </div>

      {/* Servicing summary */}
      <div className={s.section}>
        <div className={s.repaidBlock}>
          <div className={s.repaidTop}>
            <span>
              <span className={s.outstanding} data-numeric>{cur(advance.outstanding)}</span>
              <span className={s.outLabel} style={{ display: "block" }}>Outstanding balance</span>
            </span>
            <span className={s.repaidMeta}>{cur(advance.amount_repaid)} repaid of {cur(advance.principal)}<br />{Math.round(progress * 100)}% complete</span>
          </div>
          <div className={s.bigBar} role="meter" aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Repayment progress">
            <div className={s.bigBarFill} style={{ width: `${Math.round(progress * 100)}%` }} />
          </div>
        </div>
        <div className={s.metrics}>
          <div className={s.metric}><span className={s.metricLabel}>Days past due</span><span className={s.metricValue} data-tone={advance.days_past_due >= 60 ? "critical" : advance.days_past_due > 0 ? "caution" : undefined} data-numeric>{advance.days_past_due}</span></div>
          <div className={s.metric}><span className={s.metricLabel}>Worst DPD</span><span className={s.metricValue} data-numeric>{advance.worst_dpd}</span></div>
          <div className={s.metric}><span className={s.metricLabel}>Missed installments</span><span className={s.metricValue} data-tone={advance.missed_installments > 0 ? "caution" : undefined} data-numeric>{advance.missed_installments}</span></div>
          <div className={s.metric}><span className={s.metricLabel}>Next due</span><span className={s.metricValue}>{advance.next_due_date ? shortDate(advance.next_due_date) : "—"}</span></div>
        </div>
      </div>

      {/* Servicing actions */}
      <div className={s.section}>
        <p className={s.sectionTitle}>Servicing</p>
        {closed ? (
          <div className={s.readonlyNote}><Lock aria-hidden /> This advance is {advance.delinquency_state === "settled" ? "settled and fully repaid" : "written off"}. No further servicing actions are available.</div>
        ) : !canRecord && !canAdjust ? (
          <div className={s.readonlyNote}><Lock aria-hidden /> You have read-only access. Payments are recorded by a Finance Officer; waivers and write-offs by a Company Admin.</div>
        ) : action === "none" ? (
          <>
            <div className={s.actionBar}>
              {canRecord && <Button variant="primary" icon={Banknote} onClick={() => setAction("record")}>Record payment</Button>}
              {canAdjust && <Button variant="secondary" icon={HandCoins} onClick={() => setAction("waive")}>Waive balance</Button>}
              {canAdjust && <Button variant="danger" icon={FileX2} onClick={() => setAction("writeoff")}>Write off</Button>}
            </div>
            <p className={s.hint} style={{ marginTop: "var(--space-sm)" }}>Every action appends an immutable entry to the cash ledger below. Waivers and write-offs are loss decisions, separated from payment recording by role.</p>
          </>
        ) : action === "record" ? (
          <PaymentForm advance={advance} onCancel={() => setAction("none")} onSubmit={recordPayment} />
        ) : action === "waive" ? (
          <WaiveForm advance={advance} onCancel={() => setAction("none")} onSubmit={waive} />
        ) : (
          <WriteOffForm advance={advance} onCancel={() => setAction("none")} onSubmit={writeOff} />
        )}
      </div>

      {/* Schedule */}
      <div className={s.section}>
        <p className={s.sectionTitle}>Repayment schedule</p>
        <div className={s.tableScroll}>
          <table className={s.table}>
            <thead>
              <tr>
                <th scope="col">#</th><th scope="col">Due date</th>
                <th scope="col" className={s.num}>Amount due</th><th scope="col" className={s.num}>Paid</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {advance.schedule.map((i: Installment) => {
                const meta = INSTALLMENT_META[i.status];
                return (
                  <tr key={i.installment_number}>
                    <td><span className={s.instNum} data-numeric>{i.installment_number}</span></td>
                    <td className={s.muted}>{shortDate(i.due_date)}</td>
                    <td className={s.num} data-numeric>{cur(i.amount_due)}</td>
                    <td className={s.num} data-numeric>{i.amount_paid > 0 ? cur(i.amount_paid) : "—"}</td>
                    <td><StatusPill tone={meta.tone} dot>{meta.label}</StatusPill></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Ledger */}
      <div className={s.section}>
        <div className={s.sectionHead}>
          <span className={s.sectionTitle}>Cash ledger</span>
          <span className={s.sectionNote}><Info aria-hidden /> Append-only · immutable</span>
        </div>
        <div className={s.ledger}>
          {advance.ledger.map((ev) => {
            const meta = LEDGER_META[ev.event_type];
            const Icon = EVENT_ICON[ev.event_type];
            const reducesBalance = ev.event_type === "payment_posted" || ev.event_type === "waiver" || ev.event_type === "write_off";
            const sign = reducesBalance ? "−" : "+";
            const canReverse = canRecord && ev.event_type === "payment_posted" && !advance.ledger.some((o) => o.reverses_event_id === ev.event_id);
            return (
              <div className={s.event} key={ev.event_id}>
                <span className={s.eventIcon} data-tone={meta.tone} aria-hidden><Icon strokeWidth={2} /></span>
                <div className={s.eventMain}>
                  <div className={s.eventTop}>
                    <span className={s.eventLabel}>{meta.label}</span>
                    <span className={s.eventAmt} data-sign={reducesBalance ? "down" : "up"} data-numeric>{sign}{cur(ev.amount)}</span>
                  </div>
                  <span className={s.eventMeta}>
                    {shortDate(ev.effective_date)} · {ev.source} · {ev.actor}
                    {canReverse && <> · <button className={s.reverseBtn} onClick={() => reverse(ev)}>Reverse</button></>}
                  </span>
                  {ev.note && <span className={s.eventNote}>{ev.note}</span>}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className={s.provenance}>
        <span><Hash aria-hidden width={13} height={13} /> {advance.recommendation_id}</span>
        <span><CalendarDays aria-hidden width={13} height={13} /> Disbursed {shortDate(advance.disbursed_at)}</span>
      </div>
    </div>
  );
}

/* ------------------------------- Forms --------------------------------- */
function PaymentForm({ advance, onCancel, onSubmit }: { advance: AdvanceServicing; onCancel: () => void; onSubmit: (amount: number, note: string) => void }) {
  const nextDue = advance.schedule.find((i) => i.status === "missed" || i.status === "scheduled");
  const [amount, setAmount] = useState(String(nextDue?.amount_due ?? 0));
  const [note, setNote] = useState("");
  return (
    <form className={s.form} onSubmit={(e) => { e.preventDefault(); onSubmit(Number(amount), note); }}>
      <p className={s.formTitle}>Record a payment</p>
      <div className={s.fields}>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="pay-amount">Amount</label>
          <input id="pay-amount" className={s.input} type="number" min={1} max={advance.outstanding} step={50} value={amount} onChange={(e) => setAmount(e.target.value)} />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="pay-note">Note (optional)</label>
          <input id="pay-note" className={s.input} type="text" value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Off-cycle manual payment" />
        </div>
      </div>
      <div className={s.formButtons}>
        <Button type="submit" variant="primary" disabled={Number(amount) <= 0}>Post payment</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
      <p className={s.previewNote}>Preview — appends to the ledger and updates this screen, but isn’t persisted to the backend.</p>
    </form>
  );
}
function WaiveForm({ advance, onCancel, onSubmit }: { advance: AdvanceServicing; onCancel: () => void; onSubmit: (amount: number, reason: string) => void }) {
  const [amount, setAmount] = useState(String(advance.outstanding));
  const [reason, setReason] = useState("");
  return (
    <form className={s.form} onSubmit={(e) => { e.preventDefault(); onSubmit(Number(amount), reason); }}>
      <p className={s.formTitle}>Waive part of the balance</p>
      <div className={s.fields}>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="wv-amount">Amount to waive</label>
          <input id="wv-amount" className={s.input} type="number" min={1} max={advance.outstanding} step={50} value={amount} onChange={(e) => setAmount(e.target.value)} />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="wv-reason">Reason (required)</label>
          <input id="wv-reason" className={s.input} type="text" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why is this balance being waived?" required />
        </div>
      </div>
      <div className={s.formButtons}>
        <Button type="submit" variant="primary" disabled={reason.trim().length < 6 || Number(amount) <= 0}>Waive balance</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
      <p className={s.previewNote}>Preview — recorded as a loss adjustment in the ledger; not persisted.</p>
    </form>
  );
}
function WriteOffForm({ advance, onCancel, onSubmit }: { advance: AdvanceServicing; onCancel: () => void; onSubmit: (reason: string) => void }) {
  const [reason, setReason] = useState("");
  return (
    <form className={s.form} onSubmit={(e) => { e.preventDefault(); onSubmit(reason); }}>
      <p className={s.formTitle}>Write off {currency(advance.outstanding)}</p>
      <div className={s.field}>
        <label className={s.fieldLabel} htmlFor="wo-reason">Reason (required)</label>
        <textarea id="wo-reason" className={s.textarea} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why is this advance being written off as a loss?" required />
      </div>
      <div className={s.formButtons}>
        <Button type="submit" variant="danger" disabled={reason.trim().length < 8}>Confirm write-off</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
      <p className={s.previewNote}>Preview — a write-off is a loss decision recorded immutably in the ledger; not persisted here.</p>
    </form>
  );
}
