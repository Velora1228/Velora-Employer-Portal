/* ============================================================================
   Mock fixtures — shaped exactly like the backend responses. One data boundary
   (getOperationsData) so wiring to the live API later is a single swap.
   Includes the honest edge scenarios the dashboard must handle:
     healthy  — mature, populated book
     young    — live program, nothing matured yet (null maturity metrics)
     empty    — brand-new tenant, zero advances
   Plus a `stale` flag that ages the recompute for the freshness state.
   ========================================================================== */

import type {
  AdvancesData, AdvanceServicing, AuditData, AuditEntry, ConcentrationData, DelinquencyState,
  EmployeeProfile, ImportReport, Installment,
  LedgerEvent, OperationsData, OversightData, PipelineData, PipelineRequest, PolicyData, PolicyVersion,
  PortfolioData, RosterData, RollRate, Tenant, TrendPoint, VintageCohort,
} from "./types";
import type { Viewer, Role } from "./permissions";

/** Fixed clock so SSR and client agree (no Date.now hydration drift). */
export const NOW = new Date("2026-07-20T09:14:00");
const AS_OF = "2026-07-20";

export const TENANT: Tenant = {
  company_id: "cmp_northwind",
  name: "Northwind Trading Co.",
  currency: "USD",
  locale: "en-US",
  max_portfolio_exposure: 2_000_000,
};

export const VIEWERS: Record<Role, Viewer> = {
  company_admin: { name: "Dana Whitfield", email: "dana.whitfield@northwind.com", role: "company_admin" },
  finance_officer: { name: "Marcus Reyes", email: "marcus.reyes@northwind.com", role: "finance_officer" },
  hr_manager: { name: "Priya Nair", email: "priya.nair@northwind.com", role: "hr_manager" },
  compliance_officer: { name: "Elena Kovač", email: "elena.kovac@northwind.com", role: "compliance_officer" },
};

export const DEFAULT_ROLE: Role = "company_admin";

export type Scenario = "healthy" | "young" | "empty";

function hoursAgo(h: number): string {
  return new Date(NOW.getTime() - h * 3_600_000).toISOString();
}
function daysAgo(d: number): string {
  return new Date(NOW.getTime() - d * 86_400_000).toISOString();
}
function inDays(d: number): string {
  return new Date(NOW.getTime() + d * 86_400_000).toISOString().slice(0, 10);
}

/* -------------------------------------------------------------------------- */
/*  HEALTHY — a mature mid-size employer book                                 */
/* -------------------------------------------------------------------------- */

const healthy = (stale: boolean): OperationsData => ({
  freshness: {
    as_of: AS_OF,
    last_recomputed_at: stale ? daysAgo(4) : hoursAgo(3),
    stale,
  },
  summary: {
    as_of: AS_OF,
    active_advances: 428,
    employees_with_advances: 391,
    outstanding_exposure: 1_242_580,
    total_disbursed: 8_940_300,
    funded_advances: 1_206,
    average_advance_size: 2_903,
    default_rate: 0.021,
    write_off_rate: 0.006,
    on_time_repayment_rate: 0.947,
    delinquency_distribution: {
      current: 372, dpd_1_29: 31, dpd_30_59: 12,
      dpd_60_89: 7, dpd_90_plus: 6, settled: 214, written_off: 9,
    },
  },
  delinquency: {
    total: 651,
    buckets: {
      current: { count: 372, outstanding: 1_041_200 },
      dpd_1_29: { count: 31, outstanding: 118_400 },
      dpd_30_59: { count: 12, outstanding: 41_900 },
      dpd_60_89: { count: 7, outstanding: 24_600 },
      dpd_90_plus: { count: 6, outstanding: 16_480 },
      settled: { count: 214, outstanding: 0 },
      written_off: { count: 9, outstanding: 0 },
    },
  },
  earlyWarning: {
    as_of: AS_OF,
    first_payment_default_rate: 0.014,
    delinquent_advances: 56,
    recent_defaults_30d: 3,
    total_tracked: 428,
  },
  repayment: {
    installments: 5_842,
    paid: 5_531,
    on_time_rate: 0.947,
    missed: 188,
    partial: 123,
    avg_days_to_pay: 1.8,
  },
  pendingApprovals: [
    { request_id: "req_8841", employee_name: "Aisha Mensah", employee_external_id: "NW-2231", department: "Warehouse", requested_amount: 3_200, requested_period_months: 4, recommended_amount: 3_200, recommended_period_months: 4, risk_classification: "low", probability_of_repayment: 0.96, approval_recommendation: "approve", submitted_at: hoursAgo(2), urgency: "standard" },
    { request_id: "req_8839", employee_name: "Tomás Herrera", employee_external_id: "NW-1874", department: "Logistics", requested_amount: 5_000, requested_period_months: 6, recommended_amount: 4_000, recommended_period_months: 6, risk_classification: "medium", probability_of_repayment: 0.88, approval_recommendation: "modify", submitted_at: hoursAgo(5), urgency: "expedited" },
    { request_id: "req_8836", employee_name: "Grace Okafor", employee_external_id: "NW-0912", department: "Finance", requested_amount: 2_000, requested_period_months: 3, recommended_amount: 2_000, recommended_period_months: 3, risk_classification: "low", probability_of_repayment: 0.97, approval_recommendation: "approve", submitted_at: hoursAgo(21), urgency: "standard" },
    { request_id: "req_8830", employee_name: "Liang Wu", employee_external_id: "NW-3055", department: "Warehouse", requested_amount: 6_500, requested_period_months: 8, recommended_amount: 0, recommended_period_months: 0, risk_classification: "high", probability_of_repayment: 0.62, approval_recommendation: "reject", submitted_at: daysAgo(1), urgency: "standard" },
    { request_id: "req_8827", employee_name: "Fatima Al-Sayed", employee_external_id: "NW-2688", department: "Sales", requested_amount: 4_200, requested_period_months: 5, recommended_amount: 4_200, recommended_period_months: 5, risk_classification: "medium", probability_of_repayment: 0.85, approval_recommendation: "approve", submitted_at: daysAgo(1), urgency: "standard" },
    { request_id: "req_8821", employee_name: "Noah Brooks", employee_external_id: "NW-1120", department: "Support", requested_amount: 1_500, requested_period_months: 2, recommended_amount: 1_500, recommended_period_months: 2, risk_classification: "low", probability_of_repayment: 0.98, approval_recommendation: "approve", submitted_at: daysAgo(2), urgency: "standard" },
  ],
  exceptions: [
    { recommendation_id: "adv_5510", employee_name: "Derek Osei", employee_external_id: "NW-0774", delinquency_state: "dpd_90_plus", days_past_due: 97, outstanding_amount: 3_180, missed_installments: 4, oldest_unpaid_due_date: daysAgo(97).slice(0, 10), first_payment_default: false },
    { recommendation_id: "adv_5482", employee_name: "Sofia Marchetti", employee_external_id: "NW-1290", delinquency_state: "dpd_60_89", days_past_due: 71, outstanding_amount: 2_640, missed_installments: 3, oldest_unpaid_due_date: daysAgo(71).slice(0, 10), first_payment_default: false },
    { recommendation_id: "adv_5470", employee_name: "James Cole", employee_external_id: "NW-3301", delinquency_state: "dpd_30_59", days_past_due: 42, outstanding_amount: 1_910, missed_installments: 2, oldest_unpaid_due_date: daysAgo(42).slice(0, 10), first_payment_default: true },
    { recommendation_id: "adv_5455", employee_name: "Yuki Tanaka", employee_external_id: "NW-0488", delinquency_state: "dpd_30_59", days_past_due: 33, outstanding_amount: 2_050, missed_installments: 2, oldest_unpaid_due_date: daysAgo(33).slice(0, 10), first_payment_default: false },
    { recommendation_id: "adv_5441", employee_name: "Amara Diallo", employee_external_id: "NW-2907", delinquency_state: "dpd_1_29", days_past_due: 12, outstanding_amount: 980, missed_installments: 1, oldest_unpaid_due_date: daysAgo(12).slice(0, 10), first_payment_default: false },
  ],
  attention: [
    { employee_id: "emp_0774", employee_name: "Derek Osei", employee_external_id: "NW-0774", department: "Warehouse", reason: "delinquent_advance", outstanding_amount: 3_180, detail: "97 days past due · 4 missed installments", effective_date: null },
    { employee_id: "emp_4102", employee_name: "Ravi Kapoor", employee_external_id: "NW-4102", department: "Logistics", reason: "resignation", outstanding_amount: 2_400, detail: "Resigned — last working day " + new Date(inDays(9)).toLocaleDateString("en-US", { month: "short", day: "numeric" }), effective_date: inDays(9) },
    { employee_id: "emp_1290", employee_name: "Sofia Marchetti", employee_external_id: "NW-1290", department: "Sales", reason: "delinquent_advance", outstanding_amount: 2_640, detail: "71 days past due · 3 missed installments", effective_date: null },
    { employee_id: "emp_2213", employee_name: "Kwame Boateng", employee_external_id: "NW-2213", department: "Support", reason: "contract_ending", outstanding_amount: 1_750, detail: "Contract ends in 18 days · advance runs 3 months", effective_date: inDays(18) },
    { employee_id: "emp_3560", employee_name: "Hannah Lindqvist", employee_external_id: "NW-3560", department: "Finance", reason: "notice_flag", outstanding_amount: 1_120, detail: "Notice period flagged in last import", effective_date: null },
    { employee_id: "emp_2907", employee_name: "Amara Diallo", employee_external_id: "NW-2907", department: "Warehouse", reason: "delinquent_advance", outstanding_amount: 980, detail: "12 days past due · 1 missed installment", effective_date: null },
  ],
  activity: [
    { id: "act_1", kind: "roster_imported", summary: "Monthly roster import processed", actor: "Priya Nair", at: hoursAgo(4), import_stats: { created: 23, updated: 512, failed: 4 } },
    { id: "act_2", kind: "employee_added", summary: "Added Elena Ford (NW-4188) to Sales", actor: "Priya Nair", at: hoursAgo(6) },
    { id: "act_3", kind: "history_event", summary: "Kwame Boateng — promotion recorded", actor: "System", at: hoursAgo(9) },
    { id: "act_4", kind: "employee_deactivated", summary: "Deactivated Ravi Kapoor (NW-4102)", actor: "Dana Whitfield", at: daysAgo(1) },
    { id: "act_5", kind: "consent_updated", summary: "Banking-data consent renewed for 12 employees", actor: "System", at: daysAgo(1) },
    { id: "act_6", kind: "employee_updated", summary: "Updated compensation for 8 employees", actor: "Priya Nair", at: daysAgo(2) },
  ],
  alerts: [
    { id: "alrt_1", kind: "monitoring", severity: "warning", title: "First-payment default rate above baseline", detail: "FPD rate 1.4% vs 0.9% trailing baseline over the last 30 days.", metric: "first_payment_default_rate", value: 0.014, threshold: 0.012, at: hoursAgo(3) },
    { id: "alrt_2", kind: "import", severity: "warning", title: "4 rows failed in the latest roster import", detail: "Invalid employment_type on 3 rows, missing net_salary on 1. Re-upload the corrected rows.", at: hoursAgo(4) },
    { id: "alrt_3", kind: "monitoring", severity: "info", title: "Concentration steady in Warehouse", detail: "Warehouse holds 28% of outstanding exposure, within the 35% guidance.", metric: "concentration_warehouse", value: 0.28, threshold: 0.35, at: daysAgo(1) },
  ],
});

/* -------------------------------------------------------------------------- */
/*  YOUNG — program is live but nothing has matured (null maturity metrics)   */
/* -------------------------------------------------------------------------- */

const young = (): OperationsData => ({
  freshness: { as_of: AS_OF, last_recomputed_at: hoursAgo(2), stale: false },
  summary: {
    as_of: AS_OF,
    active_advances: 14,
    employees_with_advances: 14,
    outstanding_exposure: 41_900,
    total_disbursed: 44_600,
    funded_advances: 15,
    average_advance_size: 2_973,
    default_rate: null,
    write_off_rate: null,
    on_time_repayment_rate: null,
    delinquency_distribution: { current: 14 },
  },
  delinquency: {
    total: 14,
    buckets: { current: { count: 14, outstanding: 41_900 } },
  },
  earlyWarning: {
    as_of: AS_OF,
    first_payment_default_rate: null,
    delinquent_advances: 0,
    recent_defaults_30d: 0,
    total_tracked: 14,
  },
  repayment: {
    installments: 18,
    paid: 6,
    on_time_rate: null,
    missed: 0,
    partial: 0,
    avg_days_to_pay: null,
  },
  pendingApprovals: [
    { request_id: "req_0007", employee_name: "Oliver Reed", employee_external_id: "NW-0031", department: "Operations", requested_amount: 2_500, requested_period_months: 3, recommended_amount: 2_500, recommended_period_months: 3, risk_classification: "low", probability_of_repayment: 0.95, approval_recommendation: "approve", submitted_at: hoursAgo(3), urgency: "standard" },
    { request_id: "req_0006", employee_name: "Mei Lin", employee_external_id: "NW-0028", department: "Finance", requested_amount: 1_800, requested_period_months: 2, recommended_amount: 1_800, recommended_period_months: 2, risk_classification: "low", probability_of_repayment: 0.97, approval_recommendation: "approve", submitted_at: daysAgo(1), urgency: "standard" },
  ],
  exceptions: [],
  attention: [
    { employee_id: "emp_0031", employee_name: "Oliver Reed", employee_external_id: "NW-0031", department: "Operations", reason: "contract_ending", outstanding_amount: 2_500, detail: "Contract ends in 22 days · advance runs 3 months", effective_date: inDays(22) },
  ],
  activity: [
    { id: "act_y1", kind: "roster_imported", summary: "Initial roster import processed", actor: "Priya Nair", at: daysAgo(6), import_stats: { created: 132, updated: 0, failed: 0 } },
    { id: "act_y2", kind: "employee_added", summary: "Added 3 employees to Operations", actor: "Priya Nair", at: daysAgo(4) },
  ],
  alerts: [
    { id: "alrt_y1", kind: "monitoring", severity: "info", title: "Outcome metrics not yet available", detail: "No advances have reached maturity as of Jul 20, 2026. Default and repayment rates will populate as the book seasons.", at: hoursAgo(2) },
  ],
});

/* -------------------------------------------------------------------------- */
/*  EMPTY — brand-new tenant, zero advances                                   */
/* -------------------------------------------------------------------------- */

const empty = (): OperationsData => ({
  freshness: { as_of: AS_OF, last_recomputed_at: hoursAgo(1), stale: false },
  summary: {
    as_of: AS_OF,
    active_advances: 0,
    employees_with_advances: 0,
    outstanding_exposure: 0,
    total_disbursed: 0,
    funded_advances: 0,
    average_advance_size: 0,
    default_rate: null,
    write_off_rate: null,
    on_time_repayment_rate: null,
    delinquency_distribution: {},
  },
  delinquency: { total: 0, buckets: {} },
  earlyWarning: { as_of: AS_OF, first_payment_default_rate: null, delinquent_advances: 0, recent_defaults_30d: 0, total_tracked: 0 },
  repayment: { installments: 0, paid: 0, on_time_rate: null, missed: 0, partial: 0, avg_days_to_pay: null },
  pendingApprovals: [],
  exceptions: [],
  attention: [],
  activity: [
    { id: "act_e1", kind: "roster_imported", summary: "Roster import processed — program ready", actor: "Priya Nair", at: daysAgo(1), import_stats: { created: 240, updated: 0, failed: 0 } },
  ],
  alerts: [],
});

export function getOperationsData(scenario: Scenario, stale = false): OperationsData {
  switch (scenario) {
    case "young": return young();
    case "empty": return empty();
    case "healthy":
    default: return healthy(stale);
  }
}

/* ==========================================================================
   Portfolio analytics — the deep section behind the dashboard snapshot.
   Reuses the shared summary/delinquency/etc. from getOperationsData so the
   two surfaces never disagree, then adds trends / vintage / roll-rates /
   concentration.
   ========================================================================== */

const MONTHS = [
  "2025-08", "2025-09", "2025-10", "2025-11", "2025-12",
  "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07",
];

const healthyTrends: TrendPoint[] = [
  { month: "2025-08", disbursed: 412_000, advances: 142, defaults: 2 },
  { month: "2025-09", disbursed: 468_500, advances: 161, defaults: 3 },
  { month: "2025-10", disbursed: 501_200, advances: 173, defaults: 2 },
  { month: "2025-11", disbursed: 559_800, advances: 190, defaults: 4 },
  { month: "2025-12", disbursed: 690_400, advances: 232, defaults: 5 },
  { month: "2026-01", disbursed: 604_100, advances: 205, defaults: 3 },
  { month: "2026-02", disbursed: 638_900, advances: 214, defaults: 4 },
  { month: "2026-03", disbursed: 712_600, advances: 238, defaults: 3 },
  { month: "2026-04", disbursed: 745_300, advances: 249, defaults: 5 },
  { month: "2026-05", disbursed: 803_700, advances: 268, defaults: 4 },
  { month: "2026-06", disbursed: 861_200, advances: 287, defaults: 6 },
  { month: "2026-07", disbursed: 512_400, advances: 171, defaults: 3 },
];

const healthyVintage: VintageCohort[] = [
  { cohort: "2025-08", count: 142, disbursed: 412_000, defaulted: 5, default_rate: 0.035, mature: true },
  { cohort: "2025-09", count: 161, disbursed: 468_500, defaulted: 5, default_rate: 0.031, mature: true },
  { cohort: "2025-10", count: 173, disbursed: 501_200, defaulted: 4, default_rate: 0.023, mature: true },
  { cohort: "2025-11", count: 190, disbursed: 559_800, defaulted: 5, default_rate: 0.026, mature: true },
  { cohort: "2025-12", count: 232, disbursed: 690_400, defaulted: 4, default_rate: 0.017, mature: true },
  { cohort: "2026-01", count: 205, disbursed: 604_100, defaulted: 3, default_rate: 0.015, mature: true },
  { cohort: "2026-02", count: 214, disbursed: 638_900, defaulted: 2, default_rate: 0.009, mature: true },
  { cohort: "2026-03", count: 238, disbursed: 712_600, defaulted: 2, default_rate: 0.008, mature: false },
  { cohort: "2026-04", count: 249, disbursed: 745_300, defaulted: 1, default_rate: null, mature: false },
  { cohort: "2026-05", count: 268, disbursed: 803_700, defaulted: 0, default_rate: null, mature: false },
];

const healthyRollRates: RollRate[] = [
  { from_state: "current", to_state: "current", count: 351 },
  { from_state: "current", to_state: "dpd_1_29", count: 18 },
  { from_state: "dpd_1_29", to_state: "current", count: 19 },
  { from_state: "dpd_1_29", to_state: "dpd_1_29", count: 6 },
  { from_state: "dpd_1_29", to_state: "dpd_30_59", count: 6 },
  { from_state: "dpd_30_59", to_state: "dpd_1_29", count: 3 },
  { from_state: "dpd_30_59", to_state: "dpd_30_59", count: 4 },
  { from_state: "dpd_30_59", to_state: "dpd_60_89", count: 5 },
  { from_state: "dpd_60_89", to_state: "dpd_30_59", count: 1 },
  { from_state: "dpd_60_89", to_state: "dpd_60_89", count: 2 },
  { from_state: "dpd_60_89", to_state: "dpd_90_plus", count: 4 },
  { from_state: "dpd_90_plus", to_state: "dpd_90_plus", count: 4 },
  { from_state: "dpd_90_plus", to_state: "written_off", count: 2 },
];

const healthyConcentration: ConcentrationData = {
  by_department: {
    Warehouse: 347_920, Logistics: 261_940, Sales: 211_240,
    Support: 174_960, Finance: 149_110, Operations: 97_410,
  },
  by_employment_type: { full_time: 908_060, contract: 236_890, part_time: 97_630 },
  top_exposures: [
    { employee_id: "emp_0774", employee_name: "Derek Osei", department: "Warehouse", outstanding: 3_180 },
    { employee_id: "emp_1290", employee_name: "Sofia Marchetti", department: "Sales", outstanding: 2_640 },
    { employee_id: "emp_4102", employee_name: "Ravi Kapoor", department: "Logistics", outstanding: 2_400 },
    { employee_id: "emp_0488", employee_name: "Yuki Tanaka", department: "Support", outstanding: 2_050 },
    { employee_id: "emp_3301", employee_name: "James Cole", department: "Warehouse", outstanding: 1_910 },
  ],
};

export function getPortfolioData(scenario: Scenario, stale = false): PortfolioData {
  const base = getOperationsData(scenario, stale);
  const shared = {
    freshness: base.freshness,
    summary: base.summary,
    delinquency: base.delinquency,
    earlyWarning: base.earlyWarning,
    repayment: base.repayment,
  };

  if (scenario === "empty") {
    return { ...shared, trends: [], vintage: [], rollRates: [], concentration: { by_department: {}, by_employment_type: {}, top_exposures: [] } };
  }

  if (scenario === "young") {
    return {
      ...shared,
      trends: [
        { month: "2026-06", disbursed: 2_700, advances: 1, defaults: 0 },
        { month: "2026-07", disbursed: 41_900, advances: 14, defaults: 0 },
      ],
      vintage: [
        { cohort: "2026-06", count: 1, disbursed: 2_700, defaulted: 0, default_rate: null, mature: false },
        { cohort: "2026-07", count: 14, disbursed: 41_900, defaulted: 0, default_rate: null, mature: false },
      ],
      rollRates: [{ from_state: "current", to_state: "current", count: 6 }],
      concentration: {
        by_department: { Operations: 26_400, Finance: 15_500 },
        by_employment_type: { full_time: 38_200, contract: 3_700 },
        top_exposures: [
          { employee_id: "emp_0031", employee_name: "Oliver Reed", department: "Operations", outstanding: 2_500 },
          { employee_id: "emp_0028", employee_name: "Mei Lin", department: "Finance", outstanding: 1_800 },
        ],
      },
    };
  }

  return {
    ...shared,
    trends: healthyTrends,
    vintage: healthyVintage,
    rollRates: healthyRollRates,
    concentration: healthyConcentration,
  };
}

/* ==========================================================================
   Advance pipeline — requests, recommendations, and decisions.
   ========================================================================== */

const pipelineHealthy: PipelineRequest[] = [
  {
    request_id: "req_8841", employee_name: "Aisha Mensah", employee_external_id: "NW-2231",
    department: "Warehouse", employment_type: "full_time", gross_salary: 46_000, net_monthly: 3_050,
    purpose: "Emergency home repair", urgency: "standard", status: "ready_for_review", submitted_at: hoursAgo(2),
    recommendation: {
      probability_of_repayment: 0.96, risk_score: 14, risk_classification: "low", confidence_level: "high",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 3_200, requested_period_months: 4, horizon_capped_period_months: 4,
      affordability_cap_amount: 3_650, recommended_amount: 3_200, recommended_period_months: 4,
      explanation: [
        { label: "Tenure 3.1 years", direction: "positive", weight: 0.9, detail: "Well above the 6-month minimum; stable employment." },
        { label: "No prior advances", direction: "positive", weight: 0.7, detail: "No concurrent obligations reducing disposable income." },
        { label: "Repayment 22% of disposable", direction: "positive", weight: 0.8, detail: "Comfortably within the 35% deduction ceiling." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: null,
  },
  {
    request_id: "req_8839", employee_name: "Tomás Herrera", employee_external_id: "NW-1874",
    department: "Logistics", employment_type: "full_time", gross_salary: 52_000, net_monthly: 3_420,
    purpose: "Medical expense", urgency: "expedited", status: "ready_for_review", submitted_at: hoursAgo(5),
    recommendation: {
      probability_of_repayment: 0.88, risk_score: 34, risk_classification: "medium", confidence_level: "high",
      approval_recommendation: "modify", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 5_000, requested_period_months: 6, horizon_capped_period_months: 6,
      affordability_cap_amount: 4_000, recommended_amount: 4_000, recommended_period_months: 6,
      explanation: [
        { label: "Requested 1.46× monthly net", direction: "negative", weight: 0.8, detail: "Exceeds affordability at requested amount; capped to $4,000." },
        { label: "Tenure 2.4 years", direction: "positive", weight: 0.6, detail: "Established employment history." },
        { label: "On-time on prior advance", direction: "positive", weight: 0.7, detail: "One prior advance repaid fully and on time." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: null,
  },
  {
    request_id: "req_8836", employee_name: "Grace Okafor", employee_external_id: "NW-0912",
    department: "Finance", employment_type: "full_time", gross_salary: 61_000, net_monthly: 3_980,
    purpose: "Tuition payment", urgency: "standard", status: "ready_for_review", submitted_at: hoursAgo(21),
    recommendation: {
      probability_of_repayment: 0.97, risk_score: 9, risk_classification: "low", confidence_level: "high",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 2_000, requested_period_months: 3, horizon_capped_period_months: 3,
      affordability_cap_amount: 5_200, recommended_amount: 2_000, recommended_period_months: 3,
      explanation: [
        { label: "Tenure 5.6 years", direction: "positive", weight: 1.0, detail: "Long, stable tenure." },
        { label: "Low request vs capacity", direction: "positive", weight: 0.8, detail: "Request is well under the affordability cap." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: null,
  },
  {
    request_id: "req_8830", employee_name: "Liang Wu", employee_external_id: "NW-3055",
    department: "Warehouse", employment_type: "contract", gross_salary: 39_000, net_monthly: 2_610,
    purpose: "Debt consolidation", urgency: "standard", status: "ready_for_review", submitted_at: daysAgo(1),
    recommendation: {
      probability_of_repayment: 0.62, risk_score: 71, risk_classification: "high", confidence_level: "medium",
      approval_recommendation: "reject", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 6_500, requested_period_months: 8, horizon_capped_period_months: 5,
      affordability_cap_amount: 2_100, recommended_amount: 0, recommended_period_months: 0,
      explanation: [
        { label: "Contract ends in 5 months", direction: "negative", weight: 0.9, detail: "Repayment horizon capped below requested term." },
        { label: "Requested 2.5× monthly net", direction: "negative", weight: 1.0, detail: "Far exceeds affordability; cap is $2,100." },
        { label: "One late repayment on record", direction: "negative", weight: 0.6, detail: "A prior advance had a 20-day-late installment." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: null,
  },
  {
    request_id: "req_8828", employee_name: "Priya Raman", employee_external_id: "NW-2044",
    department: "Sales", employment_type: "part_time", gross_salary: 22_000, net_monthly: 1_510,
    purpose: "Travel", urgency: "standard", status: "not_eligible", submitted_at: daysAgo(1),
    recommendation: {
      probability_of_repayment: 0, risk_score: 0, risk_classification: "very_high", confidence_level: "high",
      approval_recommendation: "not_eligible", eligibility_result: "not_eligible",
      not_eligible_reasons: ["Tenure 4 months — below the 6-month minimum", "Two concurrent active advances (max 1)"],
      requested_amount: 1_800, requested_period_months: 4, horizon_capped_period_months: 4,
      affordability_cap_amount: 0, recommended_amount: 0, recommended_period_months: 0,
      explanation: [],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: null,
  },
  {
    request_id: "req_8815", employee_name: "Fatima Al-Sayed", employee_external_id: "NW-2688",
    department: "Sales", employment_type: "full_time", gross_salary: 48_500, net_monthly: 3_180,
    purpose: "Family event", urgency: "standard", status: "approved", submitted_at: daysAgo(3),
    recommendation: {
      probability_of_repayment: 0.85, risk_score: 38, risk_classification: "medium", confidence_level: "high",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 4_200, requested_period_months: 5, horizon_capped_period_months: 5,
      affordability_cap_amount: 4_500, recommended_amount: 4_200, recommended_period_months: 5,
      explanation: [
        { label: "Tenure 4.2 years", direction: "positive", weight: 0.8, detail: "Stable employment." },
        { label: "Repayment 29% of disposable", direction: "positive", weight: 0.6, detail: "Within the deduction ceiling." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: {
      action: "approved", decided_by: "Marcus Reyes", decided_at: daysAgo(2), override_flag: false,
      final_amount: 4_200, final_period_months: 5, reason: "Meets policy; recommendation accepted.",
    },
  },
  {
    request_id: "req_8802", employee_name: "Noah Brooks", employee_external_id: "NW-1120",
    department: "Support", employment_type: "full_time", gross_salary: 44_000, net_monthly: 2_900,
    purpose: "Car repair", urgency: "standard", status: "modified_approved", submitted_at: daysAgo(4),
    recommendation: {
      probability_of_repayment: 0.79, risk_score: 46, risk_classification: "medium", confidence_level: "medium",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 3_500, requested_period_months: 3, horizon_capped_period_months: 3,
      affordability_cap_amount: 3_800, recommended_amount: 3_500, recommended_period_months: 3,
      explanation: [
        { label: "Recent role change", direction: "negative", weight: 0.5, detail: "Role changed 2 months ago; slight uncertainty." },
        { label: "On-time history", direction: "positive", weight: 0.7, detail: "Two prior advances repaid on time." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: {
      action: "modified", decided_by: "Marcus Reyes", decided_at: daysAgo(3), override_flag: true,
      final_amount: 3_000, final_period_months: 4, reason: "Extended the term and trimmed the amount to ease the monthly deduction after the recent role change.",
    },
  },
  {
    request_id: "req_8790", employee_name: "Kenji Watanabe", employee_external_id: "NW-3410",
    department: "Logistics", employment_type: "full_time", gross_salary: 50_000, net_monthly: 3_300,
    purpose: "Relocation", urgency: "expedited", status: "rejected", submitted_at: daysAgo(5),
    recommendation: {
      probability_of_repayment: 0.71, risk_score: 58, risk_classification: "high", confidence_level: "medium",
      approval_recommendation: "modify", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 5_500, requested_period_months: 6, horizon_capped_period_months: 6,
      affordability_cap_amount: 3_400, recommended_amount: 3_400, recommended_period_months: 6,
      explanation: [
        { label: "Requested 1.67× monthly net", direction: "negative", weight: 0.9, detail: "Above affordability; engine capped to $3,400." },
        { label: "Existing company loan", direction: "negative", weight: 0.7, detail: "Active company loan reduces disposable income." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: {
      action: "rejected", decided_by: "Marcus Reyes", decided_at: daysAgo(4), override_flag: true,
      final_amount: null, final_period_months: null, reason: "Combined deductions with the existing company loan would exceed a prudent share of take-home pay. Declined; suggested reapplying after the loan closes.",
    },
  },
  {
    request_id: "req_8781", employee_name: "Sara Lindholm", employee_external_id: "NW-1652",
    department: "Finance", employment_type: "full_time", gross_salary: 58_000, net_monthly: 3_800,
    purpose: "Home deposit", urgency: "standard", status: "withdrawn", submitted_at: daysAgo(6),
    recommendation: {
      probability_of_repayment: 0.93, risk_score: 19, risk_classification: "low", confidence_level: "high",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 2_800, requested_period_months: 4, horizon_capped_period_months: 4,
      affordability_cap_amount: 5_000, recommended_amount: 2_800, recommended_period_months: 4,
      explanation: [
        { label: "Tenure 6.1 years", direction: "positive", weight: 0.9, detail: "Long tenure." },
      ],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: null,
  },
  {
    request_id: "req_8776", employee_name: "Diego Santos", employee_external_id: "NW-2891",
    department: "Warehouse", employment_type: "full_time", gross_salary: 43_000, net_monthly: 2_840,
    purpose: "Utility arrears", urgency: "expedited", status: "pending_assessment", submitted_at: hoursAgo(1),
    recommendation: {
      probability_of_repayment: 0, risk_score: 0, risk_classification: "low", confidence_level: "low",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 1_200, requested_period_months: 2, horizon_capped_period_months: 2,
      affordability_cap_amount: 0, recommended_amount: 0, recommended_period_months: 0,
      explanation: [],
      model_version: "risk-v4.2", policy_version: 7,
    },
    decision: null,
  },
];

const pipelineYoung: PipelineRequest[] = [
  {
    request_id: "req_0007", employee_name: "Oliver Reed", employee_external_id: "NW-0031",
    department: "Operations", employment_type: "contract", gross_salary: 41_000, net_monthly: 2_700,
    purpose: "Equipment", urgency: "standard", status: "ready_for_review", submitted_at: hoursAgo(3),
    recommendation: {
      probability_of_repayment: 0.95, risk_score: 16, risk_classification: "low", confidence_level: "medium",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 2_500, requested_period_months: 3, horizon_capped_period_months: 3,
      affordability_cap_amount: 3_100, recommended_amount: 2_500, recommended_period_months: 3,
      explanation: [
        { label: "Within affordability", direction: "positive", weight: 0.8, detail: "Request under the cap." },
        { label: "Thin repayment history", direction: "negative", weight: 0.4, detail: "New program — limited observed behaviour, so confidence is medium." },
      ],
      model_version: "risk-v4.2", policy_version: 1,
    },
    decision: null,
  },
  {
    request_id: "req_0006", employee_name: "Mei Lin", employee_external_id: "NW-0028",
    department: "Finance", employment_type: "full_time", gross_salary: 55_000, net_monthly: 3_600,
    purpose: "Medical", urgency: "standard", status: "ready_for_review", submitted_at: daysAgo(1),
    recommendation: {
      probability_of_repayment: 0.97, risk_score: 8, risk_classification: "low", confidence_level: "medium",
      approval_recommendation: "approve", eligibility_result: "eligible", not_eligible_reasons: [],
      requested_amount: 1_800, requested_period_months: 2, horizon_capped_period_months: 2,
      affordability_cap_amount: 4_800, recommended_amount: 1_800, recommended_period_months: 2,
      explanation: [{ label: "Low request vs capacity", direction: "positive", weight: 0.9, detail: "Small request relative to income." }],
      model_version: "risk-v4.2", policy_version: 1,
    },
    decision: null,
  },
];

export function getPipelineData(scenario: Scenario, stale = false): PipelineData {
  const freshness = getOperationsData(scenario, stale).freshness;
  if (scenario === "empty") return { freshness, requests: [] };
  if (scenario === "young") return { freshness, requests: pipelineYoung };
  return { freshness, requests: pipelineHealthy };
}

/* ==========================================================================
   Advances (servicing) — schedule + append-only ledger generated from a
   compact config so the fixtures stay consistent and small.
   ========================================================================== */

function addMonths(base: Date, m: number): Date {
  const d = new Date(base.getTime());
  d.setMonth(d.getMonth() + m);
  return d;
}
function iso(d: Date): string { return d.toISOString(); }
function ymd(d: Date): string { return d.toISOString().slice(0, 10); }

interface AdvanceCfg {
  id: string; name: string; ext: string; dept: string; purpose: string;
  principal: number; term: number; disbursedMonthsAgo: number;
  paid: number;                 // installments fully paid
  state: DelinquencyState; dpd: number; missed: number;
  fpd?: boolean; everDefaulted?: boolean; latePaidIdx?: number[]; // installments paid a few days late
}

function makeAdvance(cfg: AdvanceCfg): AdvanceServicing {
  const per = Math.round(cfg.principal / cfg.term);
  const disbursed = new Date(NOW.getTime() - cfg.disbursedMonthsAgo * 2_592_000_000);
  const schedule: Installment[] = [];
  const ledger: LedgerEvent[] = [];
  let eid = 1;
  const mk = (t: LedgerEvent["event_type"], amount: number, eff: Date, source: LedgerEvent["source"], note: string | null, actor: string, reverses: string | null = null): LedgerEvent =>
    ({ event_id: `${cfg.id}-e${eid++}`, event_type: t, amount, effective_date: iso(eff), recorded_at: iso(eff), reverses_event_id: reverses, source, note, actor });

  ledger.push(mk("disbursement", cfg.principal, disbursed, "disbursement", "Advance disbursed to employee", "System"));

  let repaid = 0;
  const late = new Set(cfg.latePaidIdx ?? []);
  for (let i = 1; i <= cfg.term; i++) {
    const due = addMonths(disbursed, i);
    const amount_due = i === cfg.term ? cfg.principal - per * (cfg.term - 1) : per;
    let status: Installment["status"] = "scheduled";
    let amount_paid = 0;
    let paid_at: string | null = null;
    if (i <= cfg.paid) {
      status = "paid";
      amount_paid = amount_due;
      const pd = late.has(i) ? new Date(due.getTime() + 6 * 86_400_000) : due;
      paid_at = iso(pd);
      repaid += amount_due;
      ledger.push(mk("payment_posted", amount_due, pd, "payroll", late.has(i) ? "Payroll deduction (late)" : "Payroll deduction", "System"));
    } else if (due.getTime() < NOW.getTime()) {
      status = "missed";
    }
    schedule.push({ installment_number: i, due_date: ymd(due), amount_due, amount_paid, paid_at, status });
  }

  const outstanding = cfg.state === "written_off" ? 0 : cfg.principal - repaid;
  const nextUnpaid = schedule.find((s) => s.status !== "paid" && s.status !== "waived");
  const settled = cfg.state === "settled" || cfg.state === "written_off";

  if (cfg.state === "written_off") {
    const woDate = new Date(NOW.getTime() - 5 * 86_400_000);
    ledger.push(mk("write_off", cfg.principal - repaid, woDate, "adjustment", "Written off — uncollectable after 120+ DPD", "Dana Whitfield"));
  }
  if (cfg.state === "settled") {
    // ensure fully repaid
  }

  return {
    recommendation_id: cfg.id, employee_name: cfg.name, employee_external_id: cfg.ext,
    department: cfg.dept, purpose: cfg.purpose, principal: cfg.principal, term_months: cfg.term,
    disbursed_at: iso(disbursed),
    outstanding, amount_repaid: repaid,
    delinquency_state: cfg.state, days_past_due: cfg.dpd, worst_dpd: Math.max(cfg.dpd, cfg.everDefaulted ? 95 : cfg.dpd),
    missed_installments: cfg.missed, first_payment_default: cfg.fpd ?? false, ever_defaulted: cfg.everDefaulted ?? false,
    next_due_date: settled ? null : nextUnpaid ? nextUnpaid.due_date : null,
    settled_at: cfg.state === "settled" ? ymd(new Date(NOW.getTime() - 8 * 86_400_000)) : null,
    schedule, ledger,
  };
}

const advancesHealthy: AdvanceServicing[] = [
  makeAdvance({ id: "adv_5533", name: "Aisha Mensah", ext: "NW-2231", dept: "Warehouse", purpose: "Emergency home repair", principal: 3_200, term: 4, disbursedMonthsAgo: 1, paid: 1, state: "current", dpd: 0, missed: 0 }),
  makeAdvance({ id: "adv_5528", name: "Grace Okafor", ext: "NW-0912", dept: "Finance", purpose: "Tuition payment", principal: 2_000, term: 3, disbursedMonthsAgo: 2, paid: 2, state: "current", dpd: 0, missed: 0 }),
  makeAdvance({ id: "adv_5441", name: "Amara Diallo", ext: "NW-2907", dept: "Warehouse", purpose: "Car repair", principal: 1_600, term: 4, disbursedMonthsAgo: 2, paid: 1, state: "dpd_1_29", dpd: 12, missed: 1 }),
  makeAdvance({ id: "adv_5455", name: "Yuki Tanaka", ext: "NW-0488", dept: "Support", purpose: "Medical expense", principal: 3_000, term: 5, disbursedMonthsAgo: 3, paid: 1, state: "dpd_30_59", dpd: 33, missed: 2 }),
  makeAdvance({ id: "adv_5470", name: "James Cole", ext: "NW-3301", dept: "Warehouse", purpose: "Relocation", principal: 2_800, term: 4, disbursedMonthsAgo: 3, paid: 0, state: "dpd_30_59", dpd: 42, missed: 2, fpd: true }),
  makeAdvance({ id: "adv_5482", name: "Sofia Marchetti", ext: "NW-1290", dept: "Sales", purpose: "Family event", principal: 3_600, term: 6, disbursedMonthsAgo: 4, paid: 1, state: "dpd_60_89", dpd: 71, missed: 3 }),
  makeAdvance({ id: "adv_5510", name: "Derek Osei", ext: "NW-0774", dept: "Warehouse", purpose: "Debt consolidation", principal: 4_500, term: 6, disbursedMonthsAgo: 5, paid: 2, state: "dpd_90_plus", dpd: 97, missed: 4, everDefaulted: true }),
  makeAdvance({ id: "adv_5390", name: "Fatima Al-Sayed", ext: "NW-2688", dept: "Sales", purpose: "Home deposit", principal: 2_400, term: 3, disbursedMonthsAgo: 4, paid: 3, state: "settled", dpd: 0, missed: 0, latePaidIdx: [2] }),
  makeAdvance({ id: "adv_5288", name: "Tobias Frank", ext: "NW-0355", dept: "Logistics", purpose: "Personal", principal: 3_000, term: 5, disbursedMonthsAgo: 7, paid: 1, state: "written_off", dpd: 128, missed: 4, everDefaulted: true }),
];

const advancesYoung: AdvanceServicing[] = [
  makeAdvance({ id: "adv_0012", name: "Oliver Reed", ext: "NW-0031", dept: "Operations", purpose: "Equipment", principal: 2_500, term: 3, disbursedMonthsAgo: 1, paid: 1, state: "current", dpd: 0, missed: 0 }),
  makeAdvance({ id: "adv_0009", name: "Mei Lin", ext: "NW-0028", dept: "Finance", purpose: "Medical", principal: 1_800, term: 2, disbursedMonthsAgo: 0.5, paid: 0, state: "current", dpd: 0, missed: 0 }),
];

export function getAdvancesData(scenario: Scenario, stale = false): AdvancesData {
  const freshness = getOperationsData(scenario, stale).freshness;
  if (scenario === "empty") return { freshness, advances: [] };
  if (scenario === "young") return { freshness, advances: advancesYoung };
  return { freshness, advances: advancesHealthy };
}

/* ==========================================================================
   Roster — employees with full profiles (obligations, consents, history).
   ========================================================================== */

const banking = (granted: string, expires: string) =>
  ({ consent_type: "banking_data" as const, status: "granted" as const, granted_at: granted, expires_at: expires });
const bureau = (granted: string, expires: string) =>
  ({ consent_type: "bureau_data" as const, status: "granted" as const, granted_at: granted, expires_at: expires });
const joined = (id: string, date: string) =>
  ({ event_id: `${id}-h0`, event_type: "joined" as const, event_date: date, detail: "Joined the company" });

const rosterHealthy: EmployeeProfile[] = [
  {
    employee_id: "emp_2231", external_id: "NW-2231", name: "Aisha Mensah", job_role: "Forklift Operator",
    department: "Warehouse", work_location: "Dallas DC", employment_type: "full_time", status: "active",
    date_of_joining: "2023-05-14", gross_salary: 46_000, net_salary: 36_600, fixed_variable_split: { fixed: 90, variable: 10 },
    contract_end_date: null, probation_status: "passed", notice_flag: false, resignation_date: null, active_advances: 1,
    obligations: [{ obligation_id: "ob_1", obligation_type: "prior_advance", source_recommendation_id: "adv_5533", outstanding_balance: 2_400, monthly_deduction: 800, status: "active" }],
    consents: [banking("2023-05-14", "2028-05-14"), bureau("2026-02-01", "2027-02-01")],
    history: [joined("emp_2231", "2023-05-14"), { event_id: "emp_2231-h1", event_type: "promotion", event_date: "2025-01-10", detail: "Promoted to Forklift Operator" }],
  },
  {
    employee_id: "emp_0912", external_id: "NW-0912", name: "Grace Okafor", job_role: "Financial Analyst",
    department: "Finance", work_location: "Chicago HQ", employment_type: "full_time", status: "active",
    date_of_joining: "2020-11-02", gross_salary: 61_000, net_salary: 47_800, fixed_variable_split: { fixed: 85, variable: 15 },
    contract_end_date: null, probation_status: "passed", notice_flag: false, resignation_date: null, active_advances: 1,
    obligations: [{ obligation_id: "ob_2", obligation_type: "prior_advance", source_recommendation_id: "adv_5528", outstanding_balance: 666, monthly_deduction: 667, status: "active" }],
    consents: [banking("2024-01-12", "2027-01-12")],
    history: [joined("emp_0912", "2020-11-02"), { event_id: "emp_0912-h1", event_type: "compensation_change", event_date: "2025-06-01", detail: "Annual compensation review — +4.2%" }],
  },
  {
    employee_id: "emp_2907", external_id: "NW-2907", name: "Amara Diallo", job_role: "Picker",
    department: "Warehouse", work_location: "Dallas DC", employment_type: "full_time", status: "active",
    date_of_joining: "2022-08-19", gross_salary: 41_000, net_salary: 33_100, fixed_variable_split: { fixed: 100, variable: 0 },
    contract_end_date: null, probation_status: "passed", notice_flag: false, resignation_date: null, active_advances: 1,
    obligations: [{ obligation_id: "ob_3", obligation_type: "prior_advance", source_recommendation_id: "adv_5441", outstanding_balance: 1_200, monthly_deduction: 400, status: "active" }],
    consents: [banking("2022-08-19", "2028-08-19")],
    history: [joined("emp_2907", "2022-08-19")],
  },
  {
    employee_id: "emp_0774", external_id: "NW-0774", name: "Derek Osei", job_role: "Loader",
    department: "Warehouse", work_location: "Dallas DC", employment_type: "full_time", status: "active",
    date_of_joining: "2021-03-01", gross_salary: 43_000, net_salary: 34_800, fixed_variable_split: { fixed: 100, variable: 0 },
    contract_end_date: null, probation_status: "passed", notice_flag: false, resignation_date: null, active_advances: 1,
    obligations: [{ obligation_id: "ob_4", obligation_type: "prior_advance", source_recommendation_id: "adv_5510", outstanding_balance: 3_000, monthly_deduction: 750, status: "active" }],
    consents: [banking("2021-03-01", "2027-03-01")],
    history: [joined("emp_0774", "2021-03-01"), { event_id: "emp_0774-h1", event_type: "disciplinary", event_date: "2026-05-02", detail: "Attendance review recorded" }],
  },
  {
    employee_id: "emp_1290", external_id: "NW-1290", name: "Sofia Marchetti", job_role: "Account Executive",
    department: "Sales", work_location: "Remote", employment_type: "full_time", status: "active",
    date_of_joining: "2022-01-24", gross_salary: 58_000, net_salary: 44_100, fixed_variable_split: { fixed: 65, variable: 35 },
    contract_end_date: null, probation_status: "passed", notice_flag: false, resignation_date: null, active_advances: 1,
    obligations: [
      { obligation_id: "ob_5", obligation_type: "prior_advance", source_recommendation_id: "adv_5482", outstanding_balance: 3_000, monthly_deduction: 600, status: "active" },
      { obligation_id: "ob_5b", obligation_type: "emi", source_recommendation_id: null, outstanding_balance: 4_200, monthly_deduction: 350, status: "active" },
    ],
    consents: [banking("2022-01-24", "2028-01-24"), bureau("2024-03-01", "2027-03-01")],
    history: [joined("emp_1290", "2022-01-24")],
  },
  {
    employee_id: "emp_4102", external_id: "NW-4102", name: "Ravi Kapoor", job_role: "Delivery Driver",
    department: "Logistics", work_location: "Dallas DC", employment_type: "full_time", status: "active",
    date_of_joining: "2021-09-13", gross_salary: 44_500, net_salary: 35_900, fixed_variable_split: { fixed: 95, variable: 5 },
    contract_end_date: null, probation_status: "passed", notice_flag: true, resignation_date: inDays(9), active_advances: 1,
    obligations: [{ obligation_id: "ob_6", obligation_type: "prior_advance", source_recommendation_id: null, outstanding_balance: 2_400, monthly_deduction: 600, status: "active" }],
    consents: [banking("2021-09-13", "2027-09-13")],
    history: [joined("emp_4102", "2021-09-13"), { event_id: "emp_4102-h1", event_type: "leave", event_date: "2026-07-14", detail: "Resignation submitted — 2 weeks notice" }],
  },
  {
    employee_id: "emp_2213", external_id: "NW-2213", name: "Kwame Boateng", job_role: "Support Lead",
    department: "Support", work_location: "Remote", employment_type: "contract", status: "active",
    date_of_joining: "2024-02-05", gross_salary: 52_000, net_salary: 41_600, fixed_variable_split: { fixed: 100, variable: 0 },
    contract_end_date: inDays(18), probation_status: "passed", notice_flag: false, resignation_date: null, active_advances: 1,
    obligations: [{ obligation_id: "ob_7", obligation_type: "prior_advance", source_recommendation_id: null, outstanding_balance: 1_750, monthly_deduction: 583, status: "active" }],
    consents: [banking("2024-02-05", "2027-02-05")],
    history: [joined("emp_2213", "2024-02-05"), { event_id: "emp_2213-h1", event_type: "promotion", event_date: "2026-07-11", detail: "Promoted to Support Lead" }],
  },
  {
    employee_id: "emp_3560", external_id: "NW-3560", name: "Hannah Lindqvist", job_role: "Accountant",
    department: "Finance", work_location: "Chicago HQ", employment_type: "full_time", status: "active",
    date_of_joining: "2023-10-30", gross_salary: 54_000, net_salary: 42_300, fixed_variable_split: { fixed: 90, variable: 10 },
    contract_end_date: null, probation_status: "passed", notice_flag: true, resignation_date: null, active_advances: 1,
    obligations: [{ obligation_id: "ob_8", obligation_type: "company_loan", source_recommendation_id: null, outstanding_balance: 1_120, monthly_deduction: 280, status: "active" }],
    consents: [banking("2023-10-30", "2026-10-30")],
    history: [joined("emp_3560", "2023-10-30")],
  },
  {
    employee_id: "emp_2044", external_id: "NW-2044", name: "Priya Raman", job_role: "Sales Associate",
    department: "Sales", work_location: "Remote", employment_type: "part_time", status: "active",
    date_of_joining: "2026-03-15", gross_salary: 22_000, net_salary: 18_400, fixed_variable_split: { fixed: 70, variable: 30 },
    contract_end_date: null, probation_status: "on_probation", notice_flag: false, resignation_date: null, active_advances: 0,
    obligations: [],
    consents: [banking("2026-03-15", "2029-03-15")],
    history: [joined("emp_2044", "2026-03-15")],
  },
  {
    employee_id: "emp_4188", external_id: "NW-4188", name: "Elena Ford", job_role: "Sales Associate",
    department: "Sales", work_location: "Chicago HQ", employment_type: "full_time", status: "active",
    date_of_joining: "2026-07-20", gross_salary: 47_000, net_salary: 37_400, fixed_variable_split: { fixed: 75, variable: 25 },
    contract_end_date: null, probation_status: "on_probation", notice_flag: false, resignation_date: null, active_advances: 0,
    obligations: [],
    consents: [banking("2026-07-20", "2029-07-20")],
    history: [joined("emp_4188", "2026-07-20")],
  },
  {
    employee_id: "emp_0355", external_id: "NW-0355", name: "Tobias Frank", job_role: "Coordinator",
    department: "Logistics", work_location: "Dallas DC", employment_type: "full_time", status: "inactive",
    date_of_joining: "2020-06-08", gross_salary: 45_000, net_salary: 36_000, fixed_variable_split: { fixed: 100, variable: 0 },
    contract_end_date: null, probation_status: "passed", notice_flag: false, resignation_date: "2026-06-30", active_advances: 0,
    obligations: [{ obligation_id: "ob_9", obligation_type: "prior_advance", source_recommendation_id: "adv_5288", outstanding_balance: 0, monthly_deduction: 0, status: "closed" }],
    consents: [banking("2020-06-08", "2026-06-08")],
    history: [joined("emp_0355", "2020-06-08"), { event_id: "emp_0355-h1", event_type: "leave", event_date: "2026-06-30", detail: "Left the company" }],
  },
  {
    employee_id: "emp_0210", external_id: "NW-0210", name: "Jordan Blake", job_role: "Support Agent",
    department: "Support", work_location: "Remote", employment_type: "full_time", status: "archived",
    date_of_joining: "2019-04-22", gross_salary: 40_000, net_salary: 32_000, fixed_variable_split: { fixed: 100, variable: 0 },
    contract_end_date: null, probation_status: "passed", notice_flag: false, resignation_date: "2025-11-15", active_advances: 0,
    obligations: [],
    consents: [],
    history: [joined("emp_0210", "2019-04-22"), { event_id: "emp_0210-h1", event_type: "leave", event_date: "2025-11-15", detail: "Left the company" }],
  },
];

const rosterYoung: EmployeeProfile[] = rosterHealthy.slice(8, 10).map((e) => ({ ...e, active_advances: 0, obligations: [] }));

export const SAMPLE_IMPORT_REPORT: ImportReport = {
  total_rows: 540, created: 23, updated: 512, failed: 4, applied: false,
  file_errors: [],
  rows: [
    { row: 47, external_id: "NW-3391", name: "Owen Baptiste", outcome: "failed", error: "Invalid employment_type “freelance” (expected full_time, contract or part_time)" },
    { row: 112, external_id: "NW-3402", name: "Lena Vogel", outcome: "failed", error: "Invalid employment_type “temp”" },
    { row: 268, external_id: "NW-3550", name: "Idris Osman", outcome: "failed", error: "Invalid employment_type “intern”" },
    { row: 401, external_id: "NW-3610", name: "Mara Costa", outcome: "failed", error: "Missing required field: net_salary" },
    { row: 3, external_id: "NW-4210", name: "Marco Silva", outcome: "created", error: null },
    { row: 4, external_id: "NW-2231", name: "Aisha Mensah", outcome: "updated", error: null },
    { row: 5, external_id: "NW-0912", name: "Grace Okafor", outcome: "updated", error: null },
    { row: 6, external_id: "NW-1290", name: "Sofia Marchetti", outcome: "updated", error: null },
  ],
};

export function getRosterData(scenario: Scenario, stale = false): RosterData {
  const freshness = getOperationsData(scenario, stale).freshness;
  if (scenario === "young") return { freshness, employees: rosterYoung };
  return { freshness, employees: rosterHealthy };
}

/* ==========================================================================
   Policy — the immutable, versioned program configuration.
   ========================================================================== */

const policyVersions: PolicyVersion[] = [
  {
    version: 7, is_active: true, effective_from: "2026-05-01", effective_to: null, created_by: "Dana Whitfield",
    change_summary: "Raised the disposable-income deduction ceiling to 35% and enabled auto-approval for low-risk requests under $2,000.",
    max_advance_amount: 8_000, max_advance_pct_of_salary: 0.5, min_tenure_months: 6, max_concurrent_advances: 1,
    department_restrictions: [], role_restrictions: ["Intern", "Probationary Contractor"],
    max_repayment_period_months: 12, max_deduction_pct_of_disposable_income: 0.35,
    risk_thresholds: { low: 30, medium: 55, high: 75 },
    auto_approve_below_risk: 20, requires_second_approver_above: 5_000,
  },
  {
    version: 6, is_active: false, effective_from: "2026-01-15", effective_to: "2026-04-30", created_by: "Dana Whitfield",
    change_summary: "Lowered the maximum advance to $7,500 and tightened the minimum tenure to 6 months after a rise in first-payment defaults.",
    max_advance_amount: 7_500, max_advance_pct_of_salary: 0.5, min_tenure_months: 6, max_concurrent_advances: 1,
    department_restrictions: [], role_restrictions: ["Intern"],
    max_repayment_period_months: 12, max_deduction_pct_of_disposable_income: 0.30,
    risk_thresholds: { low: 28, medium: 52, high: 72 },
    auto_approve_below_risk: null, requires_second_approver_above: 5_000,
  },
  {
    version: 5, is_active: false, effective_from: "2025-09-01", effective_to: "2026-01-14", created_by: "Prior Administrator",
    change_summary: "Introduced a second-approver requirement for advances above $5,000.",
    max_advance_amount: 8_000, max_advance_pct_of_salary: 0.55, min_tenure_months: 3, max_concurrent_advances: 2,
    department_restrictions: ["Seasonal"], role_restrictions: ["Intern"],
    max_repayment_period_months: 12, max_deduction_pct_of_disposable_income: 0.30,
    risk_thresholds: { low: 30, medium: 55, high: 75 },
    auto_approve_below_risk: null, requires_second_approver_above: 5_000,
  },
  {
    version: 4, is_active: false, effective_from: "2025-04-10", effective_to: "2025-08-31", created_by: "Prior Administrator",
    change_summary: "Initial program configuration at launch.",
    max_advance_amount: 6_000, max_advance_pct_of_salary: 0.5, min_tenure_months: 3, max_concurrent_advances: 2,
    department_restrictions: ["Seasonal"], role_restrictions: [],
    max_repayment_period_months: 9, max_deduction_pct_of_disposable_income: 0.25,
    risk_thresholds: { low: 32, medium: 58, high: 78 },
    auto_approve_below_risk: null, requires_second_approver_above: null,
  },
];

const policyYoung: PolicyVersion[] = [
  {
    version: 1, is_active: true, effective_from: "2026-06-01", effective_to: null, created_by: "Dana Whitfield",
    change_summary: "Initial program configuration at launch.",
    max_advance_amount: 5_000, max_advance_pct_of_salary: 0.5, min_tenure_months: 6, max_concurrent_advances: 1,
    department_restrictions: [], role_restrictions: ["Intern"],
    max_repayment_period_months: 9, max_deduction_pct_of_disposable_income: 0.30,
    risk_thresholds: { low: 30, medium: 55, high: 75 },
    auto_approve_below_risk: null, requires_second_approver_above: 3_000,
  },
];

export function getPolicyData(scenario: Scenario, stale = false): PolicyData {
  const freshness = getOperationsData(scenario, stale).freshness;
  if (scenario === "young") return { freshness, versions: policyYoung };
  return { freshness, versions: policyVersions };
}

/* ==========================================================================
   Oversight — decision quality, monitoring findings, label transparency.
   ========================================================================== */

const oversightAlerts = (): OversightData["alerts"] => [
  { id: "mon_1", as_of: AS_OF, alert_type: "calibration_drift", alert_label: "Calibration drift", severity: "warning", metric: "expected_calibration_error", value: 0.061, threshold: 0.05, detail: "Predicted repayment probabilities are running slightly optimistic versus realized outcomes on the last matured cohort." },
  { id: "mon_2", as_of: AS_OF, alert_type: "fpd_spike", alert_label: "First-payment default spike", severity: "warning", metric: "first_payment_default_rate", value: 0.014, threshold: 0.012, detail: "First-payment default rate rose above the trailing baseline over the last 30 days." },
  { id: "mon_3", as_of: AS_OF, alert_type: "override_quality", alert_label: "Override quality", severity: "critical", metric: "override_bad_rate", value: 0.18, threshold: 0.12, detail: "Human overrides are producing a higher bad-outcome rate than following the engine — review recent override decisions." },
  { id: "mon_4", as_of: AS_OF, alert_type: "concentration", alert_label: "Department concentration", severity: "info", metric: "concentration_warehouse", value: 0.28, threshold: 0.35, detail: "Warehouse holds 28% of outstanding exposure — within the 35% guidance, trending up 3pts this quarter." },
  { id: "mon_5", as_of: AS_OF, alert_type: "approval_drift", alert_label: "Approval-rate drift", severity: "info", metric: "approval_rate", value: 0.86, threshold: 0.90, detail: "Approval rate has drifted down 4pts month-over-month, consistent with the tighter v7 policy." },
];

export function getOversightData(scenario: Scenario, stale = false): OversightData {
  const freshness = getOperationsData(scenario, stale).freshness;
  if (scenario === "young") {
    return {
      freshness,
      decisionQuality: { definition_version: 1, decided: 15, approved: 13, approval_rate: 0.867, overrides: 2, override_rate: 0.133, labeled: 0, override_bad_rate: null, non_override_bad_rate: null },
      alerts: [{ id: "mon_y1", as_of: AS_OF, alert_type: "coverage", alert_label: "Outcomes not yet available", severity: "info", metric: "labeled", value: 0, threshold: 0, detail: "No advances have matured, so decision-quality and calibration signals aren’t available yet." }],
      labelDefinition: { version: 1, is_active: true, name: "90-day repayment outcome", description: "An advance is labelled good if repaid to schedule through 90 days past disbursement, bad if it reaches 60+ DPD or is written off, and censored until mature.", effective_from: "2026-06-01" },
      labelCoverage: { as_of: AS_OF, definition_version: 1, total: 15, mature: 0, coverage: 0 },
      labelDistribution: { good: 0, bad: 0, indeterminate: 0, censored: 15 },
    };
  }
  return {
    freshness,
    decisionQuality: { definition_version: 3, decided: 1_206, approved: 1_037, approval_rate: 0.860, overrides: 148, override_rate: 0.123, labeled: 892, override_bad_rate: 0.18, non_override_bad_rate: 0.09 },
    alerts: oversightAlerts(),
    labelDefinition: { version: 3, is_active: true, name: "90-day repayment outcome", description: "An advance is labelled good if repaid to schedule through 90 days past disbursement, bad if it reaches 60+ DPD or is written off, and censored until it matures. Config-not-code; one definition is active at a time.", effective_from: "2026-02-01" },
    labelCoverage: { as_of: AS_OF, definition_version: 3, total: 1_206, mature: 892, coverage: 0.74 },
    labelDistribution: { good: 806, bad: 71, indeterminate: 15, censored: 314 },
  };
}

/* ==========================================================================
   Audit — immutable before/after trail + sensitive-read log.
   ========================================================================== */

const auditEntries: AuditEntry[] = [
  { id: "au_1", kind: "mutation", actor: "Dana Whitfield", action_type: "policy_publish", action_label: "Published policy version", entity_type: "policy_rules", entity_id: "v7", at: hoursAgo(3), request_context: "web · session 4f9a", access_context: null,
    before: { version: 6, max_deduction_pct: "30%", auto_approve_below_risk: "disabled" }, after: { version: 7, max_deduction_pct: "35%", auto_approve_below_risk: "20" } },
  { id: "au_2", kind: "mutation", actor: "Marcus Reyes", action_type: "decision", action_label: "Recorded advance decision", entity_type: "recommendation", entity_id: "req_8802", at: hoursAgo(5), request_context: "web · session 2c17", access_context: null,
    before: { human_decision: "—", status: "ready_for_review" }, after: { human_decision: "modified", final_amount: "$3,000", final_period_months: 4, override_flag: "true" } },
  { id: "au_3", kind: "mutation", actor: "System", action_type: "advance_disbursed", action_label: "Advance disbursed", entity_type: "recommendation", entity_id: "adv_5533", at: hoursAgo(26), request_context: "payroll batch · run 0714", access_context: null,
    before: { status: "approved" }, after: { status: "disbursed", amount: "$3,200" } },
  { id: "au_4", kind: "mutation", actor: "Marcus Reyes", action_type: "waiver", action_label: "Waived balance", entity_type: "advance", entity_id: "adv_5390", at: daysAgo(1), request_context: "web · session 91be", access_context: null,
    before: { outstanding: "$220", status: "active" }, after: { outstanding: "$0", status: "settled", waived: "$220" } },
  { id: "au_5", kind: "access", actor: "Elena Kovač", action_type: "sensitive_read", action_label: "Read monitoring attributes", entity_type: "employee_monitor_attributes", entity_id: "cohort:2026-05", at: daysAgo(1), request_context: "web · session ab30", access_context: "bias_audit", before: null, after: null },
  { id: "au_6", kind: "mutation", actor: "Priya Nair", action_type: "employee_import", action_label: "Applied roster import", entity_type: "employee", entity_id: "batch:540", at: hoursAgo(4), request_context: "web · session 77d2", access_context: null,
    before: { employees: 1_242 }, after: { employees: 1_265, created: 23, updated: 512, failed: 4 } },
  { id: "au_7", kind: "mutation", actor: "Dana Whitfield", action_type: "write_off", action_label: "Wrote off advance", entity_type: "advance", entity_id: "adv_5288", at: daysAgo(5), request_context: "web · session 4f9a", access_context: null,
    before: { outstanding: "$2,400", status: "dpd_90_plus" }, after: { outstanding: "$0", status: "written_off", loss: "$2,400" } },
  { id: "au_8", kind: "mutation", actor: "Priya Nair", action_type: "employee_update", action_label: "Updated employee", entity_type: "employee", entity_id: "NW-4102", at: daysAgo(1), request_context: "web · session 77d2", access_context: null,
    before: { status: "active", notice_flag: "false" }, after: { status: "active", notice_flag: "true", resignation_date: "2026-07-29" } },
  { id: "au_9", kind: "mutation", actor: "System", action_type: "consent_update", action_label: "Renewed consent", entity_type: "consent_record", entity_id: "batch:12", at: daysAgo(1), request_context: "consent service", access_context: null,
    before: { granted: 379 }, after: { granted: 391 } },
  { id: "au_10", kind: "access", actor: "Elena Kovač", action_type: "sensitive_read", action_label: "Read monitoring attributes", entity_type: "employee_monitor_attributes", entity_id: "cohort:2026-04", at: daysAgo(3), request_context: "web · session ab30", access_context: "compliance", before: null, after: null },
  { id: "au_11", kind: "mutation", actor: "Marcus Reyes", action_type: "settlement", action_label: "Recorded payment", entity_type: "advance", entity_id: "adv_5528", at: daysAgo(2), request_context: "web · session 2c17", access_context: null,
    before: { outstanding: "$1,333" }, after: { outstanding: "$666", event: "payment_posted" } },
  { id: "au_12", kind: "mutation", actor: "Marcus Reyes", action_type: "decision", action_label: "Recorded advance decision", entity_type: "recommendation", entity_id: "req_8790", at: daysAgo(4), request_context: "web · session 2c17", access_context: null,
    before: { human_decision: "—" }, after: { human_decision: "rejected", override_flag: "true" } },
];

export function getAuditData(scenario: Scenario, stale = false): AuditData {
  const freshness = getOperationsData(scenario, stale).freshness;
  if (scenario === "young") return { freshness, entries: auditEntries.slice(0, 3) };
  return { freshness, entries: auditEntries };
}
