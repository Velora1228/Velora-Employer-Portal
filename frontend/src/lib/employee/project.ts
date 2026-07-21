/* ============================================================================
   Projection layer — employer/server domain → employee-owned view models.

   Together with `eligibility.ts`, this is the ONLY place employer types are
   imported. Pure and deterministic: given the same employer records it always
   returns the same employee view models, and it drops every field an employee
   must not see (DPD counts, first-payment-default, ever-defaulted, ledger
   actor/source/notes, reversals and write-offs, risk/scoring fields).
   ========================================================================== */

import type {
  Installment, InstallmentStatus, LedgerEvent, AdvanceServicing,
  Obligation, Consent, DelinquencyState, EmploymentType, RequestStatus,
} from "@/lib/types";
import { EMPLOYMENT_TYPE_LABEL, OBLIGATION_LABEL, CONSENT_LABEL } from "@/lib/format";
import type {
  PayrollDeduction, DeductionStatus, EmployeeLedgerEntry, EmployeeAdvanceView,
  EmployeeAdvanceStatus, EmployeeObligationView, EmployeeConsentView, ConsentType,
  EmployeeRequestStatus, EmployeeRequestAction,
} from "./types";

/* ---- Employment ---------------------------------------------------------- */

export function employmentTypeLabel(t: EmploymentType): string {
  return EMPLOYMENT_TYPE_LABEL[t];
}

/* ---- Advance status ------------------------------------------------------ */

export function projectAdvanceStatus(d: DelinquencyState): EmployeeAdvanceStatus {
  switch (d) {
    case "current": return "on_track";
    case "settled": return "fully_repaid";
    case "written_off": return "closed";
    default: return "payment_missed"; // any dpd_* bucket
  }
}

/* ---- Schedule (installment → payroll deduction) -------------------------- */

const DEDUCTION_STATUS: Record<InstallmentStatus, DeductionStatus> = {
  scheduled: "scheduled",
  paid: "paid",
  partially_paid: "partial",
  missed: "missed",
  waived: "waived",
};

export function projectDeduction(i: Installment): PayrollDeduction {
  return {
    number: i.installment_number,
    due_date: i.due_date,
    amount: i.amount_due,
    paid: i.amount_paid,
    paid_at: i.paid_at,
    status: DEDUCTION_STATUS[i.status],
  };
}

/* ---- Ledger (redacted to the three employee-relevant kinds) -------------- */

export function projectLedger(events: LedgerEvent[]): EmployeeLedgerEntry[] {
  const out: EmployeeLedgerEntry[] = [];
  for (const e of events) {
    // Drop reversals and write-offs entirely; drop actor/source/note.
    if (e.event_type === "disbursement") {
      out.push({ id: e.event_id, kind: "disbursement", amount: e.amount, date: e.effective_date, label: "Advance paid to you" });
    } else if (e.event_type === "payment_posted") {
      out.push({ id: e.event_id, kind: "deduction", amount: e.amount, date: e.effective_date, label: "Payroll deduction" });
    } else if (e.event_type === "waiver") {
      out.push({ id: e.event_id, kind: "waiver", amount: e.amount, date: e.effective_date, label: "Balance waived by your employer" });
    }
  }
  return out;
}

/* ---- Advance ------------------------------------------------------------- */

export function projectAdvance(a: AdvanceServicing, bankLast4: string): EmployeeAdvanceView {
  const schedule = a.schedule.map(projectDeduction);
  const installmentsPaid = schedule.filter((d) => d.status === "paid" || d.status === "waived").length;
  const nextDue = a.next_due_date;
  const nextInst = nextDue ? schedule.find((d) => d.due_date === nextDue) : undefined;
  const status = projectAdvanceStatus(a.delinquency_state);

  return {
    advance_id: a.recommendation_id,
    purpose: a.purpose,
    principal: a.principal,
    term_months: a.term_months,
    disbursed_at: a.disbursed_at,
    disbursed_to_last4: bankLast4,
    outstanding: a.outstanding,
    amount_repaid: a.amount_repaid,
    next_due_date: nextDue,
    next_amount: nextInst ? nextInst.amount : null,
    installments_total: schedule.length,
    installments_paid: installmentsPaid,
    status,
    has_missed_deduction: status === "payment_missed",
    schedule,
    ledger: projectLedger(a.ledger),
  };
}

/* ---- Obligations --------------------------------------------------------- */

export function projectObligation(o: Obligation): EmployeeObligationView {
  return {
    id: o.obligation_id,
    type_label: OBLIGATION_LABEL[o.obligation_type],
    monthly_deduction: o.monthly_deduction,
    outstanding_balance: o.outstanding_balance,
    is_velora: o.obligation_type === "prior_advance",
  };
}

/* ---- Consents ------------------------------------------------------------ */

const CONSENT_PURPOSE: Record<ConsentType, string> = {
  banking_data:
    "Lets us confirm your pay and check that a repayment fits comfortably before HR reviews a request.",
  bureau_data:
    "Lets us take your wider financial commitments into account, so an advance never overstretches you.",
};

export function projectConsent(c: Consent): EmployeeConsentView {
  return {
    type: c.consent_type,
    label: CONSENT_LABEL[c.consent_type],
    status: c.status,
    granted_at: c.granted_at,
    expires_at: c.expires_at,
    purpose: CONSENT_PURPOSE[c.consent_type],
  };
}

/* ---- Request status ------------------------------------------------------ */

export function projectRequestStatus(
  s: RequestStatus,
  action: EmployeeRequestAction,
): EmployeeRequestStatus {
  if (action === "withdrawn") return "withdrawn";
  if (action === "accepted") return "approved";
  if (action === "declined") return "withdrawn";
  switch (s) {
    case "pending_assessment": return "received";
    case "ready_for_review": return "under_review";
    case "approved": return "approved";
    case "modified_approved": return "offer_modified";
    case "rejected": return "not_approved";
    case "not_eligible": return "not_available";
    case "withdrawn": return "withdrawn";
  }
}
