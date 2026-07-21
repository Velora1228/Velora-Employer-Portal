/* ============================================================================
   Employee-portal mock "backend".

   This file plays the role of the server: it owns ALL business rules (the
   eligibility verdict, the affordability cap, the tenure and single-active
   gates), builds employer/server-shaped source records — including sensitive
   scoring fields, to prove the sanitizer strips them — and then projects
   everything into employee-owned view models via `project.ts` and
   `eligibility.ts`. Getters are synchronous and return the same shapes a
   future FastAPI employee API will, so wiring the live API is a single swap.

   Scenarios (switchable via the dev-only preview control):
     healthy — an active advance on track, plus a fully-repaid one (with a
               waiver) in history; eligibility locked (single active advance)
     behind  — an active advance whose latest deduction didn't clear
               (supportive handling)
     young   — no active advance, eligible, an open request HR modified that is
               awaiting the employee's accept/decline
     empty   — brand-new: eligible, nothing yet (first-run / activation)
   ========================================================================== */

import { NOW, TENANT } from "@/lib/fixtures";
import type {
  AdvanceServicing, Installment, LedgerEvent, Obligation, Consent,
  RecommendationDetail, PolicyVersion, DelinquencyState,
} from "@/lib/types";
import {
  projectAdvance, projectObligation, projectConsent, projectRequestStatus, employmentTypeLabel,
} from "./project";
import { toEmployeeEligibility, type EligibilityFacts } from "./eligibility";
import type {
  EmployeeScenario, EmployeeSelf, EmployeeEligibility, EmployeeRequestView, EmployeeOffer,
  EmployeeRequestAction, RequestTimelineStep, Freshness, EmployeeNotification, HrMessage,
  WellbeingCard, EmployeeTimelineEvent, EmployeeDocument, EmployeeProfileView, NotificationPref,
  EmployeeDashboardData, EmployeeAdvancesData, EmployeeNotificationsData, EmployeeDocumentsData,
  EmployeeHelpData, RequestContext, HelpFaq,
} from "./types";

/* ---- Config re-exported for the UI (so it never imports employer TENANT) - */
export const CURRENCY = TENANT.currency;
export const LOCALE = TENANT.locale;
export const EMPLOYER_NAME = TENANT.name;
export { NOW };
export type { EmployeeScenario } from "./types";

/* ---- Clock helpers (fixed NOW → SSR stable) ------------------------------ */
function daysAgoIso(d: number): string { return new Date(NOW.getTime() - d * 86_400_000).toISOString(); }
function hoursAgoIso(h: number): string { return new Date(NOW.getTime() - h * 3_600_000).toISOString(); }
function inDaysDate(d: number): string { return new Date(NOW.getTime() + d * 86_400_000).toISOString().slice(0, 10); }

function freshness(stale: boolean): Freshness {
  return { as_of: "2026-07-20", updated_at: stale ? daysAgoIso(2) : hoursAgoIso(3), stale };
}

/* ---- Program policy (the "active" PolicyVersion the server would return) -- */
const PROGRAM_POLICY: PolicyVersion = {
  version: 4,
  is_active: true,
  effective_from: "2026-01-01",
  effective_to: null,
  created_by: "Priya Nair",
  change_summary: "Raised the repayment window to 12 months.",
  max_advance_amount: 5_000,
  max_advance_pct_of_salary: 0.5,
  min_tenure_months: 6,
  max_concurrent_advances: 1,
  department_restrictions: [],
  role_restrictions: [],
  max_repayment_period_months: 12,
  max_deduction_pct_of_disposable_income: 0.35,
  risk_thresholds: { low: 30, medium: 55, high: 75 },
  auto_approve_below_risk: 30,
  requires_second_approver_above: 4_000,
};

/* ---- The signed-in employee (mock; the auth seam lives in the provider) --- */
const NET_MONTHLY = 4_200;
const BANK_LAST4 = "4821";

const SELF: EmployeeSelf = {
  employee_id: "emp_self",
  external_id: "NW-4402",
  name: "Jordan Avery",
  email: "jordan.avery@northwind.com",
  job_role: "Customer Support Specialist",
  department: "Support",
  work_location: "Columbus, OH",
  employment_type_label: employmentTypeLabel("full_time"),
  date_of_joining: "2022-03-14",
  tenure_months: 52,
  net_monthly: NET_MONTHLY,
  gross_annual: 68_000,
  pay_cycle: "monthly",
  next_payday: "2026-07-31",
  bank_last4: BANK_LAST4,
  capabilities: { can_request: true, can_view_documents: true, can_manage_consent: true },
};

/* ---- Source-record builders (employer/server shaped) --------------------- */

function inst(
  n: number, due: string, amount: number, paid: number, paidAt: string | null,
  status: Installment["status"],
): Installment {
  return { installment_number: n, due_date: due, amount_due: amount, amount_paid: paid, paid_at: paidAt, status };
}

function ledger(
  id: string, type: LedgerEvent["event_type"], amount: number, date: string, note: string | null,
): LedgerEvent {
  return {
    event_id: id, event_type: type, amount,
    effective_date: date, recorded_at: `${date}T02:00:00.000Z`,
    reverses_event_id: null,
    source: type === "disbursement" ? "disbursement" : type === "payment_posted" ? "payroll" : "adjustment",
    note, actor: "system",
  };
}

/** A fully server-shaped recommendation, WITH sensitive scoring fields, so the
    sanitizer provably drops them. `eligibility_result` already reflects the
    server's gates (tenure + single-active). */
function makeRec(eligible: boolean, cap: number): RecommendationDetail {
  return {
    probability_of_repayment: 0.94,
    risk_score: 22,
    risk_classification: "low",
    confidence_level: "high",
    approval_recommendation: eligible ? "approve" : "not_eligible",
    eligibility_result: eligible ? "eligible" : "not_eligible",
    not_eligible_reasons: [],
    requested_amount: 0,
    requested_period_months: 0,
    horizon_capped_period_months: PROGRAM_POLICY.max_repayment_period_months,
    affordability_cap_amount: cap,
    recommended_amount: cap,
    recommended_period_months: PROGRAM_POLICY.max_repayment_period_months,
    explanation: [
      { label: "Tenure", direction: "positive", weight: 0.4, detail: "Long service" },
      { label: "Existing deductions", direction: "negative", weight: 0.2, detail: "Some commitments" },
    ],
    model_version: "score-v6",
    policy_version: PROGRAM_POLICY.version,
  };
}

const ROUND_100 = (x: number) => Math.max(0, Math.floor(x / 100) * 100);

/** Server-side affordability cap decision (the mapper never computes this). */
function computeMaxEligible(net: number, existingMonthly: number): number {
  const comfortMonthly = net * PROGRAM_POLICY.max_deduction_pct_of_disposable_income;
  const availMonthly = Math.max(0, comfortMonthly - existingMonthly);
  return Math.min(ROUND_100(availMonthly * PROGRAM_POLICY.max_repayment_period_months), PROGRAM_POLICY.max_advance_amount);
}

/* ---- Advances per scenario ----------------------------------------------- */

const activeAdvanceOnTrack: AdvanceServicing = {
  recommendation_id: "adv_5601",
  employee_name: SELF.name, employee_external_id: SELF.external_id, department: SELF.department,
  purpose: "Car repair", principal: 2_400, term_months: 6, disbursed_at: "2026-04-30",
  outstanding: 1_600, amount_repaid: 800,
  delinquency_state: "current", days_past_due: 0, worst_dpd: 0, missed_installments: 0,
  first_payment_default: false, ever_defaulted: false, next_due_date: "2026-07-31", settled_at: null,
  schedule: [
    inst(1, "2026-05-31", 400, 400, "2026-05-31", "paid"),
    inst(2, "2026-06-30", 400, 400, "2026-06-30", "paid"),
    inst(3, "2026-07-31", 400, 0, null, "scheduled"),
    inst(4, "2026-08-31", 400, 0, null, "scheduled"),
    inst(5, "2026-09-30", 400, 0, null, "scheduled"),
    inst(6, "2026-10-31", 400, 0, null, "scheduled"),
  ],
  ledger: [
    ledger("le_1", "disbursement", 2_400, "2026-04-30", null),
    ledger("le_2", "payment_posted", 400, "2026-05-31", null),
    ledger("le_3", "payment_posted", 400, "2026-06-30", null),
  ],
};

const activeAdvanceBehind: AdvanceServicing = {
  ...activeAdvanceOnTrack,
  outstanding: 2_000, amount_repaid: 400,
  delinquency_state: "dpd_1_29", days_past_due: 20, worst_dpd: 20, missed_installments: 1,
  schedule: [
    inst(1, "2026-05-31", 400, 400, "2026-05-31", "paid"),
    inst(2, "2026-06-30", 400, 0, null, "missed"),
    inst(3, "2026-07-31", 400, 0, null, "scheduled"),
    inst(4, "2026-08-31", 400, 0, null, "scheduled"),
    inst(5, "2026-09-30", 400, 0, null, "scheduled"),
    inst(6, "2026-10-31", 400, 0, null, "scheduled"),
  ],
  ledger: [
    ledger("le_1", "disbursement", 2_400, "2026-04-30", null),
    ledger("le_2", "payment_posted", 400, "2026-05-31", null),
  ],
};

/** A fully-repaid advance in history, where HR waived the final deduction. */
const settledAdvanceWithWaiver: AdvanceServicing = {
  recommendation_id: "adv_5210",
  employee_name: SELF.name, employee_external_id: SELF.external_id, department: SELF.department,
  purpose: "Dental treatment", principal: 1_200, term_months: 4, disbursed_at: "2025-09-30",
  outstanding: 0, amount_repaid: 900,
  delinquency_state: "settled", days_past_due: 0, worst_dpd: 0, missed_installments: 0,
  first_payment_default: false, ever_defaulted: false, next_due_date: null, settled_at: "2026-01-31",
  schedule: [
    inst(1, "2025-10-31", 300, 300, "2025-10-31", "paid"),
    inst(2, "2025-11-30", 300, 300, "2025-11-30", "paid"),
    inst(3, "2025-12-31", 300, 300, "2025-12-31", "paid"),
    inst(4, "2026-01-31", 300, 0, null, "waived"),
  ],
  ledger: [
    ledger("lw_1", "disbursement", 1_200, "2025-09-30", null),
    ledger("lw_2", "payment_posted", 300, "2025-10-31", null),
    ledger("lw_3", "payment_posted", 300, "2025-11-30", null),
    ledger("lw_4", "payment_posted", 300, "2025-12-31", null),
    ledger("lw_5", "waiver", 300, "2026-01-31", null),
  ],
};

/* ---- Obligations & consents per scenario --------------------------------- */

const externalEmi: Obligation = {
  obligation_id: "ob_emi", obligation_type: "emi", source_recommendation_id: null,
  outstanding_balance: 3_000, monthly_deduction: 250, status: "active",
};
function advanceObligation(adv: AdvanceServicing): Obligation {
  return {
    obligation_id: `ob_${adv.recommendation_id}`, obligation_type: "prior_advance",
    source_recommendation_id: adv.recommendation_id,
    outstanding_balance: adv.outstanding, monthly_deduction: adv.schedule[0]?.amount_due ?? 0, status: "active",
  };
}
function consents(bankingExpiresInDays: number): Consent[] {
  return [
    { consent_type: "banking_data", status: "granted", granted_at: daysAgoIso(400), expires_at: inDaysDate(bankingExpiresInDays) },
    { consent_type: "bureau_data", status: "granted", granted_at: daysAgoIso(400), expires_at: inDaysDate(400) },
  ];
}

/* ---- Requests (open) per scenario ---------------------------------------- */

interface RequestSource {
  request_id: string;
  submitted_at: string;
  purpose: string;
  requested_amount: number;
  requested_period_months: number;
  status: "ready_for_review" | "modified_approved";
  decision: { final_amount: number; final_period_months: number; reason: string; decided_at: string } | null;
}

const modifiedRequest: RequestSource = {
  request_id: "req_9042",
  submitted_at: daysAgoIso(3),
  purpose: "Home repair",
  requested_amount: 3_000,
  requested_period_months: 6,
  status: "modified_approved",
  decision: {
    final_amount: 2_500,
    final_period_months: 6,
    reason:
      "We adjusted the amount slightly so your monthly repayment stays comfortable against your pay. Everything else looks great — accept below and we'll get it moving.",
    decided_at: daysAgoIso(1),
  },
};

function buildTimeline(src: RequestSource, action: EmployeeRequestAction): RequestTimelineStep[] {
  const modified = src.status === "modified_approved";
  const responded = action !== "none";
  return [
    { id: "submitted", label: "Request sent", detail: null, at: src.submitted_at, state: "done" },
    { id: "review", label: "Reviewed by HR", detail: null, at: src.decision?.decided_at ?? null, state: "done" },
    modified
      ? {
          id: "offer",
          label: "HR suggested new terms",
          detail: responded ? null : "Waiting for your response",
          at: src.decision?.decided_at ?? null,
          state: responded ? "done" : "current",
        }
      : { id: "decision", label: "Decision", detail: null, at: null, state: "current" },
    {
      id: "disbursed",
      label: "Money on its way",
      detail: null,
      at: null,
      state: action === "accepted" ? "current" : "upcoming",
    },
  ];
}

function buildRequestView(src: RequestSource, action: EmployeeRequestAction): EmployeeRequestView {
  const offer: EmployeeOffer | null =
    src.status === "modified_approved" && src.decision
      ? { offered_amount: src.decision.final_amount, offered_period_months: src.decision.final_period_months, reason_plain: src.decision.reason }
      : null;
  return {
    request_id: src.request_id,
    submitted_at: src.submitted_at,
    purpose: src.purpose,
    requested_amount: src.requested_amount,
    requested_period_months: src.requested_period_months,
    status: projectRequestStatus(src.status, action),
    employee_action: action,
    offer,
    decided_at: src.decision?.decided_at ?? null,
    hr_note: src.decision?.reason ?? null,
    timeline: buildTimeline(src, action),
  };
}

/* ---- Scenario state (the single per-scenario source of truth) ------------ */

interface ScenarioState {
  advances: AdvanceServicing[];
  activeAdvance: AdvanceServicing | null;
  obligations: Obligation[];
  consents: Consent[];
  openRequest: RequestSource | null;
  eligibility: EmployeeEligibility;
}

function scenarioState(scenario: EmployeeScenario): ScenarioState {
  const tenureMet = SELF.tenure_months >= PROGRAM_POLICY.min_tenure_months;

  const build = (
    advances: AdvanceServicing[],
    active: AdvanceServicing | null,
    extraObligations: Obligation[],
    consentList: Consent[],
    openRequest: RequestSource | null,
  ): ScenarioState => {
    const obligations = [...(active ? [advanceObligation(active)] : []), ...extraObligations];
    const existingMonthly = obligations.reduce((t, o) => t + o.monthly_deduction, 0);
    const hasActive = active !== null;
    const cap = computeMaxEligible(SELF.net_monthly, existingMonthly);
    const rec = makeRec(!hasActive && tenureMet, cap);
    const facts: EligibilityFacts = {
      max_eligible_amount: cap,
      min_amount: 100,
      has_active_advance: hasActive,
      tenure_met: tenureMet,
      tenure_months: SELF.tenure_months,
      months_until_tenure: Math.max(0, PROGRAM_POLICY.min_tenure_months - SELF.tenure_months),
    };
    const eligibility = toEmployeeEligibility(rec, PROGRAM_POLICY, obligations, facts);
    return { advances, activeAdvance: active, obligations, consents: consentList, openRequest, eligibility };
  };

  switch (scenario) {
    case "healthy":
      return build([activeAdvanceOnTrack, settledAdvanceWithWaiver], activeAdvanceOnTrack, [externalEmi], consents(320), null);
    case "behind":
      return build([activeAdvanceBehind, settledAdvanceWithWaiver], activeAdvanceBehind, [externalEmi], consents(320), null);
    case "young":
      return build([], null, [externalEmi], consents(18), modifiedRequest);
    case "empty":
      return build([], null, [], consents(320), null);
  }
}

/* ---- Notifications, activity, messages, tips ----------------------------- */

function notificationsFor(scenario: EmployeeScenario, st: ScenarioState): EmployeeNotification[] {
  const list: EmployeeNotification[] = [];
  if (st.openRequest && st.openRequest.status === "modified_approved") {
    list.push({
      id: "n_offer", kind: "offer_modified", title: "Your HR team suggested new terms",
      body: "Review the updated offer and let us know if it works for you. Nothing moves until you accept.",
      at: daysAgoIso(1), read: false, actionRequired: true,
      action: { label: "Review offer", href: `/employee/request?review=${st.openRequest.request_id}` },
    });
  }
  const bankConsent = st.consents.find((c) => c.consent_type === "banking_data");
  if (bankConsent?.expires_at && new Date(`${bankConsent.expires_at}T00:00:00`).getTime() - NOW.getTime() < 30 * 86_400_000) {
    list.push({
      id: "n_consent", kind: "consent_expiring", title: "Your data permission is expiring soon",
      body: "Renew it to keep requesting advances without interruption. Your current advance isn't affected.",
      at: daysAgoIso(2), read: false, actionRequired: true,
      action: { label: "Review in Profile", href: "/employee/profile#consent" },
    });
  }
  if (scenario === "behind") {
    list.push({
      id: "n_missed", kind: "payment_missed", title: "A deduction didn't go through",
      body: "Your June deduction couldn't be taken. There's nothing to fix right now — we'll try again on your next payday.",
      at: daysAgoIso(20), read: false, actionRequired: false,
      action: { label: "See details", href: "/employee/advances" },
    });
  }
  if (scenario === "healthy" || scenario === "behind") {
    list.push({
      id: "n_disbursed", kind: "disbursed", title: "Your advance was paid",
      body: `$2,400 was sent to your account ending ${BANK_LAST4}.`,
      at: daysAgoIso(81), read: true, actionRequired: false,
    });
  }
  list.push({
    id: "n_policy", kind: "policy_updated", title: "A small change to the advance program",
    body: "You can now repay an advance over up to 12 months. Nothing you need to do.",
    at: daysAgoIso(6), read: true, actionRequired: false,
  });
  return list;
}

function hrMessagesFor(scenario: EmployeeScenario): HrMessage[] {
  if (scenario === "empty") return [];
  const base: HrMessage[] = [
    { id: "m1", from: "hr", author: "Priya from People Team", body: "Hi Jordan — just a note that our salary advance benefit is here whenever you need it. No pressure at all, it's simply there to help.", at: daysAgoIso(40) },
  ];
  if (scenario === "young") {
    base.push({ id: "m2", from: "hr", author: "Priya from People Team", body: "We've taken a look at your request and suggested a small tweak so the monthly repayment sits comfortably with your pay. Have a look whenever you're ready.", at: daysAgoIso(1) });
  }
  if (scenario === "behind") {
    base.push({ id: "m3", from: "hr", author: "Priya from People Team", body: "We noticed a deduction didn't go through this month — no problem at all. If anything's changed with your pay, just let us know and we'll sort it together.", at: daysAgoIso(19) });
  }
  return base;
}

const TIPS: WellbeingCard[] = [
  { id: "t1", title: "Build a small buffer", blurb: "Even setting aside a little each payday makes unexpected costs far less stressful.", minutes: 3 },
  { id: "t2", title: "Borrow only what you need", blurb: "A smaller advance clears sooner and leaves more of your pay each month.", minutes: 2 },
  { id: "t3", title: "Understand your pay", blurb: "Knowing your take-home helps you plan with confidence.", minutes: 4 },
];

function activityFor(scenario: EmployeeScenario, st: ScenarioState): EmployeeTimelineEvent[] {
  const events: EmployeeTimelineEvent[] = [];
  if (st.openRequest) {
    events.push({ id: "a_req", kind: "request_submitted", summary: "You requested an advance of $3,000", at: st.openRequest.submitted_at });
    if (st.openRequest.decision) events.push({ id: "a_dec", kind: "request_decision", summary: "HR suggested new terms", at: st.openRequest.decision.decided_at });
  }
  if (st.activeAdvance) {
    for (const e of st.activeAdvance.ledger) {
      if (e.event_type === "payment_posted") events.push({ id: `a_${e.event_id}`, kind: "deduction", summary: "Payroll deduction of $400", at: `${e.effective_date}T02:00:00.000Z` });
    }
    events.push({ id: "a_disb", kind: "disbursed", summary: "Your advance of $2,400 was paid to you", at: `${st.activeAdvance.disbursed_at}T02:00:00.000Z` });
  }
  return events.sort((a, b) => (a.at < b.at ? 1 : -1)).slice(0, 6);
}

/* ---- Documents ----------------------------------------------------------- */

function documentsFor(scenario: EmployeeScenario, st: ScenarioState): EmployeeDocument[] {
  const docs: EmployeeDocument[] = [
    { id: "d_terms", kind: "policy", title: "Salary advance program terms", date: "2026-01-01", advance_id: null, size_kb: 214 },
    { id: "d_privacy", kind: "policy", title: "Privacy notice", date: "2026-01-01", advance_id: null, size_kb: 156 },
    { id: "d_consent", kind: "consent_record", title: "Your consent record", date: daysAgoIso(400).slice(0, 10), advance_id: null, size_kb: 42 },
  ];
  for (const a of st.advances) {
    docs.unshift(
      { id: `d_ag_${a.recommendation_id}`, kind: "agreement", title: `Advance agreement · ${a.purpose}`, date: a.disbursed_at, advance_id: a.recommendation_id, size_kb: 98 },
      { id: `d_sc_${a.recommendation_id}`, kind: "schedule", title: `Repayment schedule · ${a.purpose}`, date: a.disbursed_at, advance_id: a.recommendation_id, size_kb: 61 },
    );
  }
  return docs;
}

/* ---- Profile ------------------------------------------------------------- */

const NOTIFICATION_PREFS: NotificationPref[] = [
  { group: "decisions", label: "Request decisions", description: "Approvals, suggested changes and anything that needs your response.", email: true, in_app: true, locked: true },
  { group: "reminders", label: "Payday reminders", description: "A heads-up the day before a deduction is taken.", email: true, in_app: true },
  { group: "repayment", label: "Repayment updates", description: "When a deduction is taken or a balance is cleared.", email: false, in_app: true },
  { group: "program", label: "Program news", description: "Occasional updates about the advance benefit.", email: false, in_app: true },
];

/* ---- Help ---------------------------------------------------------------- */

const FAQS: HelpFaq[] = [
  { id: "f1", category: "Requesting", question: "How much can I request?", answer: "It depends on your pay, how long you've been here, and anything you're already repaying — always within your employer's program limit. You'll see your available amount before you apply." },
  { id: "f2", category: "Requesting", question: "Does this affect my credit score?", answer: "No. A salary advance from your employer isn't a loan from a bank, and requesting one doesn't affect your credit score." },
  { id: "f3", category: "Repayment", question: "How do I repay?", answer: "Repayments are taken automatically from your pay each payday. There's nothing you need to do — no transfers, no reminders to action." },
  { id: "f4", category: "Repayment", question: "What if a deduction can't be taken?", answer: "It happens — usually if your pay changes. There's nothing to fix right away; we'll try again next payday, and your HR team is there to help if something's changed." },
  { id: "f5", category: "Eligibility", question: "Can I have more than one advance at a time?", answer: "Usually one at a time. Once your current advance is fully repaid, you can request another." },
  { id: "f6", category: "Leaving or leave", question: "What happens if I leave the company?", answer: "Any remaining balance is settled through your final pay where possible. If you're going on unpaid leave, talk to HR and we'll agree a plan together — you'll never be caught out." },
  { id: "f7", category: "Privacy", question: "Who can see my requests?", answer: "Only your HR and finance team, for the purpose of running the benefit. Your requests aren't shared more widely." },
];

/* ==========================================================================
   Public getters — one per surface. Each returns employee view models only.
   ========================================================================== */

export function getEmployeeDashboardData(scenario: EmployeeScenario, stale = false): EmployeeDashboardData {
  const st = scenarioState(scenario);
  const active = st.activeAdvance ? projectAdvance(st.activeAdvance, BANK_LAST4) : null;
  const notifications = notificationsFor(scenario, st);
  const openRequest = st.openRequest ? buildRequestView(st.openRequest, "none") : null;
  return {
    freshness: freshness(stale),
    employee: SELF,
    eligibility: st.eligibility,
    activeAdvance: active,
    openRequest,
    nextDeduction: active && active.next_due_date && active.next_amount != null
      ? { date: active.next_due_date, amount: active.next_amount, advance_id: active.advance_id }
      : null,
    actions: notifications.filter((n) => n.actionRequired),
    notifications,
    hrMessages: hrMessagesFor(scenario),
    tips: TIPS,
    recentActivity: activityFor(scenario, st),
  };
}

export function getEmployeeAdvancesData(scenario: EmployeeScenario, stale = false): EmployeeAdvancesData {
  const st = scenarioState(scenario);
  return {
    freshness: freshness(stale),
    advances: st.advances.map((a) => projectAdvance(a, BANK_LAST4)),
    requests: st.openRequest ? [buildRequestView(st.openRequest, "none")] : [],
  };
}

export function getEmployeeEligibility(scenario: EmployeeScenario, _stale = false): EmployeeEligibility {
  return scenarioState(scenario).eligibility;
}

export function getEmployeeRequestContext(scenario: EmployeeScenario, stale = false): RequestContext {
  const st = scenarioState(scenario);
  return {
    freshness: freshness(stale),
    employee: SELF,
    eligibility: st.eligibility,
    reasons: [
      { id: "medical", label: "Medical or dental" },
      { id: "car", label: "Car or transport" },
      { id: "home", label: "Home or rent" },
      { id: "family", label: "Family or childcare" },
      { id: "education", label: "Education or training" },
      { id: "bills", label: "Bills or utilities" },
      { id: "other", label: "Something else" },
    ],
    required_consents: st.consents.map(projectConsent),
    openRequest: st.openRequest ? buildRequestView(st.openRequest, "none") : null,
  };
}

export function getEmployeeNotifications(scenario: EmployeeScenario, stale = false): EmployeeNotificationsData {
  const st = scenarioState(scenario);
  return { freshness: freshness(stale), notifications: notificationsFor(scenario, st) };
}

export function getEmployeeDocuments(scenario: EmployeeScenario, stale = false): EmployeeDocumentsData {
  const st = scenarioState(scenario);
  return { freshness: freshness(stale), documents: documentsFor(scenario, st) };
}

export function getEmployeeProfile(scenario: EmployeeScenario, _stale = false): EmployeeProfileView {
  const st = scenarioState(scenario);
  return {
    employee: SELF,
    bank_last4: BANK_LAST4,
    emergency_contact: scenario === "empty" ? null : { name: "Sam Avery", relationship: "Sibling", phone: "+1 (614) 555-0148" },
    obligations: st.obligations.map(projectObligation),
    consents: st.consents.map(projectConsent),
    notification_prefs: NOTIFICATION_PREFS,
  };
}

export function getHelpContent(scenario: EmployeeScenario, stale = false): EmployeeHelpData {
  return { freshness: freshness(stale), faqs: FAQS, wellbeing: TIPS, hrThread: hrMessagesFor(scenario) };
}

/** The signed-in employee (the session/auth seam). App state, not domain data,
    so the provider owns it. Real auth replaces this with a session lookup. */
export function getCurrentEmployee(): EmployeeSelf {
  return SELF;
}

/** Exposed for the request wizard / offer review so they can rebuild a request
    view under an optimistic accept/decline/withdraw action. */
export function buildEmployeeRequestView(
  scenario: EmployeeScenario, action: EmployeeRequestAction,
): EmployeeRequestView | null {
  const src = scenarioState(scenario).openRequest;
  return src ? buildRequestView(src, action) : null;
}
