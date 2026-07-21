/* ============================================================================
   Employee-portal view models — the ONLY types the employee UI consumes.

   The Employee Portal is treated as a public API consumer even on mock data:
   pages import exclusively from `@/lib/employee/*` and never reach into
   `@/lib/types`, `@/lib/fixtures`, or `@/lib/permissions`. Every shape here is
   OWNED by the employee layer — hand-written allow-lists, never `Omit<...>` of
   an employer type — so a new sensitive field upstream (risk score,
   probability, model version, explanation weights, …) can NEVER leak by
   default. The type simply has no place to hold it.

   Employer domain data is projected into these shapes in exactly one place:
   `project.ts` + `eligibility.ts` (consumed by `fixtures.ts`). Those are the
   only files in the employee layer that import employer types.

   Field names match a future FastAPI employee API so the fixture layer swaps
   1:1 for live data.
   ========================================================================== */

/* ---- Scenario (mock situations; swappable via the dev preview control) --- */

export type EmployeeScenario = "healthy" | "behind" | "young" | "empty";

/* ---- Shared infra owned by the employee layer ---------------------------- */

export interface Freshness {
  /** business date the figures are computed as of */
  as_of: string;
  /** wall-clock time of the last update */
  updated_at: string;
  /** older than the expected refresh cadence */
  stale: boolean;
}

/* ---- The signed-in employee (display-ready; no employer enums) ----------- */

export interface EmployeeCapabilities {
  /** May raise a new advance request (false e.g. while off-boarding). */
  can_request: boolean;
  can_view_documents: boolean;
  can_manage_consent: boolean;
}

export interface EmployeeSelf {
  employee_id: string;
  external_id: string;
  name: string;
  email: string;
  job_role: string;
  department: string;
  work_location: string;
  employment_type_label: string;   // display-ready, e.g. "Full-time"
  date_of_joining: string;         // ISO date
  tenure_months: number;
  /** monthly take-home pay */
  net_monthly: number;
  gross_annual: number;
  pay_cycle: "monthly";
  /** ISO date of the next payroll run (when deductions are taken) */
  next_payday: string;
  /** masked — only the last four digits ever reach the client */
  bank_last4: string;
  capabilities: EmployeeCapabilities;
}

/* ---- Eligibility — sanitized projection (NO scoring internals) ----------- */

export type EligibilityFactorStatus = "met" | "limit" | "blocked";

/** One plain-language line in the "how your amount is worked out" rail.
    Derived only from policy numbers and safe employment facts — never from
    the model's explanation weights. */
export interface EligibilityFactor {
  id: string;
  label: string;
  detail: string;
  status: EligibilityFactorStatus;
}

export interface EmployeeEligibility {
  is_eligible: boolean;
  /** single-active-advance policy gate */
  has_active_advance: boolean;
  /** the most an employee can request right now (policy ∧ affordability) */
  max_eligible_amount: number;
  min_amount: number;
  term_range_months: { min: number; max: number };
  policy_limits: {
    max_advance_amount: number;
    max_repayment_period_months: number;
    /** 0..1 — comfort ceiling for total deductions vs disposable income */
    max_deduction_pct_of_disposable_income: number;
    min_tenure_months: number;
  };
  existing_obligations: {
    count: number;
    total_monthly_deduction: number;
    total_outstanding: number;
  };
  factors: EligibilityFactor[];
  /** shown only when not eligible / blocked — friendly, never raw codes */
  blockers: string[];
}

/* ---- Advances (post-disbursement, employee-safe) ------------------------- */

/** Employee-facing advance state. Internal delinquency states are relabelled
    during projection; DPD counts, first-payment-default, ever-defaulted are
    never exposed to — nor representable in — the UI. */
export type EmployeeAdvanceStatus = "on_track" | "payment_missed" | "fully_repaid" | "closed";

/** A single payroll deduction row (the employee's view of an installment). */
export type DeductionStatus = "scheduled" | "paid" | "partial" | "missed" | "waived";
export interface PayrollDeduction {
  number: number;
  due_date: string;
  amount: number;
  paid: number;
  paid_at: string | null;
  status: DeductionStatus;
}

/** A redacted ledger entry. Only the three event kinds an employee should see;
    actor / source / internal note / reversals / write-offs are dropped. */
export interface EmployeeLedgerEntry {
  id: string;
  kind: "disbursement" | "deduction" | "waiver";
  amount: number;
  date: string;                 // business date
  label: string;                // plain-language, e.g. "Deduction from June pay"
}

export interface EmployeeAdvanceView {
  advance_id: string;
  purpose: string;
  principal: number;
  term_months: number;
  disbursed_at: string;
  disbursed_to_last4: string;
  outstanding: number;
  amount_repaid: number;
  next_due_date: string | null;
  next_amount: number | null;
  installments_total: number;
  installments_paid: number;
  status: EmployeeAdvanceStatus;
  /** true when the most recent scheduled deduction didn't clear */
  has_missed_deduction: boolean;
  schedule: PayrollDeduction[];
  ledger: EmployeeLedgerEntry[];
}

/* ---- Requests, offers & timeline ----------------------------------------- */

/** Employee-facing request status — softer than the employer pipeline codes,
    and owned here so the UI never imports the employer `RequestStatus`. */
export type EmployeeRequestStatus =
  | "received" | "under_review" | "approved" | "offer_modified"
  | "not_approved" | "not_available" | "withdrawn";

export type EmployeeRequestAction = "none" | "accepted" | "declined" | "withdrawn";

/** The terms HR proposed when they modified a request. Derived from the human
    decision's final amount/period + reason — never from the recommendation. */
export interface EmployeeOffer {
  offered_amount: number;
  offered_period_months: number;
  reason_plain: string;
}

export type RequestTimelineState = "done" | "current" | "upcoming";
export interface RequestTimelineStep {
  id: string;
  label: string;
  detail: string | null;
  at: string | null;
  state: RequestTimelineState;
}

export interface EmployeeRequestView {
  request_id: string;
  submitted_at: string;
  purpose: string;
  requested_amount: number;
  requested_period_months: number;
  status: EmployeeRequestStatus;
  employee_action: EmployeeRequestAction;
  offer: EmployeeOffer | null;
  decided_at: string | null;
  hr_note: string | null;
  timeline: RequestTimelineStep[];
}

/* ---- Notifications & Action Center --------------------------------------- */

export type EmployeeNotificationKind =
  | "offer_modified"
  | "agreement_ready"
  | "consent_expiring"
  | "action_required"
  | "request_approved"
  | "request_rejected"
  | "disbursed"
  | "deduction_tomorrow"
  | "payment_missed"
  | "policy_updated"
  | "message_hr";

export interface EmployeeNotification {
  id: string;
  kind: EmployeeNotificationKind;
  title: string;
  body: string;
  at: string;
  read: boolean;
  /** action-required items surface in the dashboard Action Center */
  actionRequired: boolean;
  action?: { label: string; href: string };
}

/* ---- Personal activity timeline ------------------------------------------ */

export type EmployeeActivityKind =
  | "request_submitted" | "request_decision" | "offer_accepted"
  | "disbursed" | "deduction" | "waiver" | "advance_settled" | "consent";

export interface EmployeeTimelineEvent {
  id: string;
  kind: EmployeeActivityKind;
  summary: string;
  at: string;
}

/* ---- Messages from HR ---------------------------------------------------- */

export interface HrMessage {
  id: string;
  from: "hr" | "you";
  author: string;
  body: string;
  at: string;
}

/* ---- Documents ----------------------------------------------------------- */

export type EmployeeDocumentKind = "agreement" | "schedule" | "statement" | "policy" | "consent_record";
export interface EmployeeDocument {
  id: string;
  kind: EmployeeDocumentKind;
  title: string;
  date: string;
  advance_id: string | null;
  /** simulated size for the download affordance */
  size_kb: number;
}

/* ---- Help centre --------------------------------------------------------- */

export interface HelpFaq { id: string; category: string; question: string; answer: string; }
export interface WellbeingCard { id: string; title: string; blurb: string; minutes: number; }

/* ---- Profile ------------------------------------------------------------- */

export type ConsentType = "banking_data" | "bureau_data";
export type ConsentStatus = "granted" | "revoked" | "expired";
export interface EmployeeConsentView {
  type: ConsentType;
  label: string;
  status: ConsentStatus;
  granted_at: string | null;
  expires_at: string | null;
  /** honest, plain-language explanation of what it's used for */
  purpose: string;
}

export interface EmployeeObligationView {
  id: string;
  type_label: string;
  monthly_deduction: number;
  outstanding_balance: number;
  /** true when this obligation is itself a Velora advance */
  is_velora: boolean;
}

export interface EmergencyContact { name: string; relationship: string; phone: string; }

export type NotificationChannelGroup = "decisions" | "reminders" | "repayment" | "program";
export interface NotificationPref {
  group: NotificationChannelGroup;
  label: string;
  description: string;
  email: boolean;
  in_app: boolean;
  /** action-required alerts can't be silenced */
  locked?: boolean;
}

export interface EmployeeProfileView {
  employee: EmployeeSelf;
  bank_last4: string;
  emergency_contact: EmergencyContact | null;
  obligations: EmployeeObligationView[];
  consents: EmployeeConsentView[];
  notification_prefs: NotificationPref[];
}

/* ---- Live-simulation context (for Explore & the request wizard) ---------- */

export interface RequestReason { id: string; label: string }

export interface RequestContext {
  freshness: Freshness;
  employee: EmployeeSelf;
  eligibility: EmployeeEligibility;
  /** friendly reason categories → backend `purpose` */
  reasons: RequestReason[];
  /** consents the program requires before a request can be submitted */
  required_consents: EmployeeConsentView[];
  /** an existing open request, if any (blocks a second submission) */
  openRequest: EmployeeRequestView | null;
}

/* ---- Composed payloads (one boundary per surface) ------------------------ */

export interface EmployeeDashboardData {
  freshness: Freshness;
  employee: EmployeeSelf;
  eligibility: EmployeeEligibility;
  activeAdvance: EmployeeAdvanceView | null;
  openRequest: EmployeeRequestView | null;
  nextDeduction: { date: string; amount: number; advance_id: string } | null;
  actions: EmployeeNotification[];        // actionRequired subset
  notifications: EmployeeNotification[];
  hrMessages: HrMessage[];
  tips: WellbeingCard[];
  recentActivity: EmployeeTimelineEvent[];
}

export interface EmployeeAdvancesData {
  freshness: Freshness;
  advances: EmployeeAdvanceView[];
  requests: EmployeeRequestView[];
}

export interface EmployeeNotificationsData {
  freshness: Freshness;
  notifications: EmployeeNotification[];
}

export interface EmployeeDocumentsData {
  freshness: Freshness;
  documents: EmployeeDocument[];
}

export interface EmployeeHelpData {
  freshness: Freshness;
  faqs: HelpFaq[];
  wellbeing: WellbeingCard[];
  hrThread: HrMessage[];
}
