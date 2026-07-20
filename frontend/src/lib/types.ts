/* ============================================================================
   Domain types — mirror the Velora backend schemas (App/Schemas/*, enums.py).
   Field names match the API so the fixture layer swaps 1:1 for live data.
   ========================================================================== */

/** Delinquency states — App/Core/enums.py, ordered current -> worst -> terminal. */
export type DelinquencyState =
  | "current"
  | "dpd_1_29"
  | "dpd_30_59"
  | "dpd_60_89"
  | "dpd_90_plus"
  | "settled"
  | "written_off";

export const DELINQUENCY_ORDER: DelinquencyState[] = [
  "current",
  "dpd_1_29",
  "dpd_30_59",
  "dpd_60_89",
  "dpd_90_plus",
  "settled",
  "written_off",
];

export type RequestStatus =
  | "pending_assessment"
  | "ready_for_review"
  | "approved"
  | "modified_approved"
  | "rejected"
  | "not_eligible"
  | "withdrawn";

export type RiskClassification = "low" | "medium" | "high" | "very_high";
export type ApprovalRecommendation = "approve" | "modify" | "reject" | "not_eligible";
export type EmploymentType = "full_time" | "contract" | "part_time";
export type Severity = "info" | "warning" | "critical";

/* ---- Portfolio (GET /portfolio/summary) --------------------------------- */
export interface PortfolioSummary {
  as_of: string;
  active_advances: number;
  employees_with_advances: number;
  outstanding_exposure: number;
  total_disbursed: number;
  funded_advances: number;
  average_advance_size: number;
  /** null until advances mature — must render "Not yet observed", never 0%. */
  default_rate: number | null;
  write_off_rate: number | null;
  on_time_repayment_rate: number | null;
  delinquency_distribution: Partial<Record<DelinquencyState, number>>;
}

/* GET /portfolio/delinquency */
export interface DelinquencyBucket {
  count: number;
  outstanding: number;
}
export interface DelinquencyBuckets {
  buckets: Partial<Record<DelinquencyState, DelinquencyBucket>>;
  total: number;
}

/* GET /portfolio/early-warning */
export interface EarlyWarning {
  as_of: string;
  first_payment_default_rate: number | null;
  delinquent_advances: number;
  recent_defaults_30d: number;
  total_tracked: number;
}

/* GET /portfolio/repayment-performance */
export interface RepaymentPerformance {
  installments: number;
  paid: number;
  on_time_rate: number | null;
  missed: number;
  partial: number;
  avg_days_to_pay: number | null;
}

/* ---- Pending approvals (GET /requests?status=ready_for_review + recommendation) */
export interface PendingApproval {
  request_id: string;
  employee_name: string;
  employee_external_id: string;
  department: string;
  requested_amount: number;
  requested_period_months: number;
  recommended_amount: number;
  recommended_period_months: number;
  risk_classification: RiskClassification;
  probability_of_repayment: number; // 0..1
  approval_recommendation: ApprovalRecommendation;
  submitted_at: string; // ISO
  urgency: "standard" | "expedited";
}

/* ---- Repayment exceptions (delinquent / missed advances) ---------------- */
export interface RepaymentException {
  recommendation_id: string;
  employee_name: string;
  employee_external_id: string;
  delinquency_state: DelinquencyState;
  days_past_due: number;
  outstanding_amount: number;
  missed_installments: number;
  oldest_unpaid_due_date: string;
  first_payment_default: boolean;
}

/* ---- Employees needing attention (operational, non-protected only) ------ */
export type AttentionReason =
  | "delinquent_advance"
  | "notice_flag"
  | "resignation"
  | "contract_ending";

export interface EmployeeAttention {
  employee_id: string;
  employee_name: string;
  employee_external_id: string;
  department: string;
  reason: AttentionReason;
  /** outstanding Velora obligation tied to the flag, if any */
  outstanding_amount: number | null;
  /** human-readable specifics, e.g. "Contract ends in 18 days" */
  detail: string;
  effective_date: string | null;
}

/* ---- Recent employee activity (roster changes, history, imports) -------- */
export type ActivityKind =
  | "employee_added"
  | "employee_updated"
  | "employee_deactivated"
  | "roster_imported"
  | "history_event"
  | "consent_updated";

export interface ActivityEvent {
  id: string;
  kind: ActivityKind;
  summary: string;
  actor: string;
  at: string; // ISO
  /** import outcomes carry counts */
  import_stats?: { created: number; updated: number; failed: number };
}

/* ---- System & monitoring alerts (GET /alerts + import findings) --------- */
export type AlertKind =
  | "monitoring" // OutcomeAlert
  | "import" // failed rows in a CSV import
  | "data_freshness"; // recompute lag

export interface SystemAlert {
  id: string;
  kind: AlertKind;
  severity: Severity;
  title: string;
  detail: string;
  metric?: string;
  value?: number;
  threshold?: number;
  at: string; // ISO
}

/* ---- Data freshness envelope (recompute cadence, per PRODUCT.md) -------- */
export interface DataFreshness {
  /** business date the delinquency/outcome figures are computed as of */
  as_of: string;
  /** wall-clock time of the last ops recompute run for that as_of */
  last_recomputed_at: string;
  /** whether the recompute is older than the expected cadence */
  stale: boolean;
}

/* ---- Tenant & viewer ---------------------------------------------------- */
export interface Tenant {
  company_id: string;
  name: string;
  /** ISO 4217 */
  currency: string;
  locale: string;
  /** policy ceiling for the exposure-vs-bound framing */
  max_portfolio_exposure: number | null;
}

/* ---- The composed dashboard payload (one fetch boundary) ---------------- */
export interface OperationsData {
  freshness: DataFreshness;
  summary: PortfolioSummary;
  delinquency: DelinquencyBuckets;
  earlyWarning: EarlyWarning;
  repayment: RepaymentPerformance;
  pendingApprovals: PendingApproval[];
  exceptions: RepaymentException[];
  attention: EmployeeAttention[];
  activity: ActivityEvent[];
  alerts: SystemAlert[];
}

/* ---- Oversight (compliance: decision quality, monitoring, labels) ------- */

export interface DecisionQuality {
  definition_version: number;
  decided: number;
  approved: number;
  approval_rate: number;
  overrides: number;
  override_rate: number;
  labeled: number;                       // decisions with a matured outcome label
  override_bad_rate: number | null;      // bad-outcome rate among human overrides
  non_override_bad_rate: number | null;  // bad-outcome rate when the engine was followed
}

export interface MonitoringAlert {
  id: string;
  as_of: string;
  alert_type: string;
  alert_label: string;
  severity: Severity;
  metric: string;
  value: number;
  threshold: number;
  detail: string;
}

export interface LabelDefinition {
  version: number;
  is_active: boolean;
  name: string;
  description: string;
  effective_from: string;
}
export interface LabelCoverage {
  as_of: string;
  definition_version: number;
  total: number;
  mature: number;
  coverage: number; // mature / total, 0..1
}
export interface LabelDistribution {
  good: number;
  bad: number;
  indeterminate: number;
  censored: number;
}

export interface OversightData {
  freshness: DataFreshness;
  decisionQuality: DecisionQuality;
  alerts: MonitoringAlert[];
  labelDefinition: LabelDefinition;
  labelCoverage: LabelCoverage;
  labelDistribution: LabelDistribution;
}

/* ---- Audit (immutable before/after trail + sensitive-read log) ---------- */

export interface AuditEntry {
  id: string;
  kind: "mutation" | "access";
  actor: string;
  action_type: string;
  action_label: string;
  entity_type: string;
  entity_id: string;
  at: string;
  request_context: string;                 // session / source summary
  before: Record<string, string | number> | null;
  after: Record<string, string | number> | null;
  access_context: string | null;           // for sensitive reads
}

export interface AuditData {
  freshness: DataFreshness;
  entries: AuditEntry[];
}

/* ---- Policy (program configuration, immutable per version) -------------- */

export interface PolicyVersion {
  version: number;
  is_active: boolean;
  effective_from: string;
  effective_to: string | null;
  created_by: string;
  change_summary: string;
  // advance limits
  max_advance_amount: number;
  max_advance_pct_of_salary: number;            // 0..1 of monthly net
  // eligibility
  min_tenure_months: number;
  max_concurrent_advances: number;
  department_restrictions: string[];
  role_restrictions: string[];
  // repayment & affordability
  max_repayment_period_months: number;
  max_deduction_pct_of_disposable_income: number; // 0..1
  // risk thresholds (upper bound of risk score for each class)
  risk_thresholds: { low: number; medium: number; high: number };
  // approval config
  auto_approve_below_risk: number | null;        // auto-approve at/below this risk score
  requires_second_approver_above: number | null; // amount requiring a second approver
}

export interface PolicyData {
  freshness: DataFreshness;
  versions: PolicyVersion[]; // newest first
}

/* ---- Roster (workforce data) -------------------------------------------- */

export type EmployeeStatus = "active" | "inactive" | "archived";
export type ProbationStatus = "not_applicable" | "on_probation" | "passed";

export interface Employee {
  employee_id: string;
  external_id: string;
  name: string;
  job_role: string;
  department: string;
  work_location: string;
  employment_type: EmploymentType;
  status: EmployeeStatus;
  date_of_joining: string;
  gross_salary: number;
  net_salary: number;
  fixed_variable_split: { fixed: number; variable: number }; // percentages summing to 100
  contract_end_date: string | null;
  probation_status: ProbationStatus;
  notice_flag: boolean;
  resignation_date: string | null;
  active_advances: number;
}

export type ObligationType = "prior_advance" | "emi" | "company_loan";
export interface Obligation {
  obligation_id: string;
  obligation_type: ObligationType;
  source_recommendation_id: string | null; // wires a Velora advance to its obligation
  outstanding_balance: number;
  monthly_deduction: number;
  status: "active" | "closed";
}

export type ConsentType = "banking_data" | "bureau_data";
export interface Consent {
  consent_type: ConsentType;
  status: "granted" | "revoked" | "expired";
  granted_at: string | null;
  expires_at: string | null;
}

export type HistoryEventType =
  | "joined" | "promotion" | "role_change" | "compensation_change" | "disciplinary" | "leave";
export interface HistoryEvent {
  event_id: string;
  event_type: HistoryEventType;
  event_date: string;
  detail: string;
}

export interface EmployeeProfile extends Employee {
  obligations: Obligation[];
  consents: Consent[];
  history: HistoryEvent[];
}

/* CSV import — validate-all-then-apply report (ImportReportResponse) */
export interface ImportRow {
  row: number;
  external_id: string;
  name: string;
  outcome: "created" | "updated" | "failed";
  error: string | null;
}
export interface ImportReport {
  total_rows: number;
  created: number;
  updated: number;
  failed: number;
  applied: boolean;
  file_errors: string[];
  rows: ImportRow[];
}

export interface RosterData {
  freshness: DataFreshness;
  employees: EmployeeProfile[];
}

/* ---- Advances (post-disbursement servicing) ----------------------------- */

export type InstallmentStatus = "scheduled" | "paid" | "partially_paid" | "missed" | "waived";

/** A row in the derived repayment schedule (RepaymentRecord). */
export interface Installment {
  installment_number: number;
  due_date: string;
  amount_due: number;
  amount_paid: number;
  paid_at: string | null;
  status: InstallmentStatus;
}

export type LedgerEventType =
  | "disbursement" | "payment_posted" | "payment_reversed" | "waiver" | "write_off";

/** An entry in the append-only cash ledger (RepaymentEvent) — the source of
    truth. Positive amount reduces outstanding; disbursement/reversal increase it. */
export interface LedgerEvent {
  event_id: string;
  event_type: LedgerEventType;
  amount: number;
  effective_date: string;        // business date the money moved
  recorded_at: string;           // wall-clock time the entry was written
  reverses_event_id: string | null;
  source: "payroll" | "manual" | "adjustment" | "disbursement";
  note: string | null;
  actor: string;
}

/** One funded advance with its servicing state (recommendation + schedule +
    ledger + delinquency, joined for the servicing view). */
export interface AdvanceServicing {
  recommendation_id: string;
  employee_name: string;
  employee_external_id: string;
  department: string;
  purpose: string;
  principal: number;
  term_months: number;
  disbursed_at: string;
  // derived
  outstanding: number;
  amount_repaid: number;
  delinquency_state: DelinquencyState;
  days_past_due: number;
  worst_dpd: number;
  missed_installments: number;
  first_payment_default: boolean;
  ever_defaulted: boolean;
  next_due_date: string | null;
  settled_at: string | null;
  schedule: Installment[];
  ledger: LedgerEvent[];
}

export interface AdvancesData {
  freshness: DataFreshness;
  advances: AdvanceServicing[];
}

/* ---- Portfolio analytics (deep section behind the dashboard snapshot) ---- */

/* GET /portfolio/trends — monthly series */
export interface TrendPoint {
  month: string;       // "2026-01"
  disbursed: number;
  advances: number;
  defaults: number;
}

/* GET /portfolio/vintage — per disbursement-month cohort */
export interface VintageCohort {
  cohort: string;      // "2025-09"
  count: number;
  disbursed: number;
  defaulted: number;
  default_rate: number | null; // null while the cohort is immature
  mature: boolean;
}

/* GET /portfolio/roll-rates — state-transition counts */
export interface RollRate {
  from_state: DelinquencyState;
  to_state: DelinquencyState;
  count: number;
}

/* GET /portfolio/concentration — non-protected dims + top exposures */
export interface ConcentrationData {
  by_department: Record<string, number>;
  by_employment_type: Record<string, number>;
  top_exposures: { employee_id: string; employee_name: string; department: string; outstanding: number }[];
}

/* ---- Advance pipeline (request -> recommendation -> decision) ----------- */

export type ConfidenceLevel = "low" | "medium" | "high";
export type DecisionAction = "approved" | "modified" | "rejected";

/** One driver of the recommendation, with its direction and relative weight. */
export interface ExplanationFactor {
  label: string;
  direction: "positive" | "negative";
  weight: number; // 0..1 relative contribution
  detail: string;
}

/** Recommendation record — the engine's assessment for one request. */
export interface RecommendationDetail {
  probability_of_repayment: number; // 0..1
  risk_score: number;                // 0..100, higher = riskier
  risk_classification: RiskClassification;
  confidence_level: ConfidenceLevel;
  approval_recommendation: ApprovalRecommendation;
  eligibility_result: "eligible" | "not_eligible";
  not_eligible_reasons: string[];
  // decision-engine sequence (requested -> capped -> recommended)
  requested_amount: number;
  requested_period_months: number;
  horizon_capped_period_months: number;
  affordability_cap_amount: number;
  recommended_amount: number;
  recommended_period_months: number;
  explanation: ExplanationFactor[];
  model_version: string;
  policy_version: number;
}

/** The human approve/modify/reject record, once a decision has been made. */
export interface HumanDecision {
  action: DecisionAction;
  decided_by: string;
  decided_at: string;
  override_flag: boolean; // decision differs from the engine recommendation
  final_amount: number | null;
  final_period_months: number | null;
  reason: string | null;
}

export interface PipelineRequest {
  request_id: string;
  employee_name: string;
  employee_external_id: string;
  department: string;
  employment_type: EmploymentType;
  gross_salary: number;
  net_monthly: number;
  purpose: string;
  urgency: "standard" | "expedited";
  status: RequestStatus;
  submitted_at: string;
  recommendation: RecommendationDetail;
  decision: HumanDecision | null;
}

export interface PipelineData {
  freshness: DataFreshness;
  requests: PipelineRequest[];
}

/* The composed portfolio payload (one fetch boundary for /portfolio) */
export interface PortfolioData {
  freshness: DataFreshness;
  summary: PortfolioSummary;
  delinquency: DelinquencyBuckets;
  earlyWarning: EarlyWarning;
  repayment: RepaymentPerformance;
  trends: TrendPoint[];
  vintage: VintageCohort[];
  rollRates: RollRate[];
  concentration: ConcentrationData;
}
