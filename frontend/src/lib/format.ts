/* ============================================================================
   Formatting — locale/currency aware. Null financial metrics render honestly
   as "Not yet observed", never as 0 (see PRODUCT.md: trust through transparency).
   ========================================================================== */

import type {
  DelinquencyState, RiskClassification, Severity,
  RequestStatus, ApprovalRecommendation, ConfidenceLevel,
  InstallmentStatus, LedgerEventType,
  EmployeeStatus, EmploymentType, ObligationType, ConsentType, HistoryEventType,
} from "./types";

export const NOT_OBSERVED = "Not yet observed";

export function currency(
  value: number,
  code = "USD",
  locale = "en-US",
  opts: Intl.NumberFormatOptions = {},
): string {
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: code,
    maximumFractionDigits: 0,
    ...opts,
  }).format(value);
}

/** Compact form for large exposure figures: $1.24M, $960K.
    Built manually rather than via Intl `notation: "compact"` — ICU compact
    data differs between the Node server and the browser (e.g. "$2M" vs
    "$2.00M"), which causes SSR hydration mismatches. Plain (non-compact)
    number formatting with explicit fraction digits is stable across ICU
    versions, so scaling + suffixing here is deterministic server === client. */
export function currencyCompact(value: number, code = "USD", locale = "en-US"): string {
  const abs = Math.abs(value);
  const [divisor, suffix] =
    abs >= 1e9 ? [1e9, "B"] : abs >= 1e6 ? [1e6, "M"] : abs >= 1e3 ? [1e3, "K"] : [1, ""];
  const scaled = value / divisor;
  // up to 2 significant decimals for the compact number, trailing zeros trimmed
  const digits = suffix && !Number.isInteger(scaled) ? (Math.abs(scaled) < 10 ? 2 : 1) : 0;
  const num = new Intl.NumberFormat(locale, {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  }).format(scaled);
  const symbol =
    new Intl.NumberFormat(locale, { style: "currency", currency: code, maximumFractionDigits: 0 })
      .formatToParts(0)
      .find((p) => p.type === "currency")?.value ?? "";
  return `${symbol}${num}${suffix}`;
}

export function count(value: number, locale = "en-US"): string {
  return new Intl.NumberFormat(locale).format(value);
}

/** Percent from a 0..1 ratio. Null -> NOT_OBSERVED sentinel (caller styles it). */
export function percent(ratio: number | null, digits = 1, locale = "en-US"): string {
  if (ratio === null || ratio === undefined || Number.isNaN(ratio)) return NOT_OBSERVED;
  return new Intl.NumberFormat(locale, {
    style: "percent",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(ratio);
}

export function isObserved(ratio: number | null | undefined): ratio is number {
  return ratio !== null && ratio !== undefined && !Number.isNaN(ratio);
}

export function shortDate(iso: string, locale = "en-US"): string {
  return new Date(iso).toLocaleDateString(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function dayMonth(iso: string, locale = "en-US"): string {
  return new Date(iso).toLocaleDateString(locale, { month: "short", day: "numeric" });
}

/** "2026-07" -> "Jul". Stable across ICU versions (short month name). */
export function monthShort(ym: string, locale = "en-US"): string {
  return new Date(`${ym}-01T00:00:00`).toLocaleDateString(locale, { month: "short" });
}

/** "2025-09" -> "Sep ’25" — for vintage cohort labels. */
export function cohortLabel(ym: string, locale = "en-US"): string {
  const d = new Date(`${ym}-01T00:00:00`);
  const mon = d.toLocaleDateString(locale, { month: "short" });
  return `${mon} ’${String(d.getFullYear()).slice(2)}`;
}

/** "3 hours ago", "2 days ago" — computed against a supplied `now` for SSR stability. */
export function relativeTime(iso: string, now: Date, locale = "en-US"): string {
  const then = new Date(iso).getTime();
  const diffSec = Math.round((then - now.getTime()) / 1000);
  const abs = Math.abs(diffSec);
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ["year", 31_536_000],
    ["month", 2_592_000],
    ["week", 604_800],
    ["day", 86_400],
    ["hour", 3_600],
    ["minute", 60],
  ];
  for (const [unit, secs] of units) {
    if (abs >= secs) return rtf.format(Math.round(diffSec / secs), unit);
  }
  return rtf.format(diffSec, "second");
}

/* ---- Status vocabulary → semantic token + label ------------------------- */

export type StatusTone = "positive" | "caution" | "critical" | "info" | "neutral" | "brand";

export const DELINQUENCY_META: Record<
  DelinquencyState,
  { label: string; short: string; tone: StatusTone }
> = {
  current: { label: "Current", short: "Current", tone: "positive" },
  dpd_1_29: { label: "1–29 days past due", short: "1–29 DPD", tone: "caution" },
  dpd_30_59: { label: "30–59 days past due", short: "30–59 DPD", tone: "caution" },
  dpd_60_89: { label: "60–89 days past due", short: "60–89 DPD", tone: "critical" },
  dpd_90_plus: { label: "90+ days past due", short: "90+ DPD", tone: "critical" },
  settled: { label: "Settled", short: "Settled", tone: "neutral" },
  written_off: { label: "Written off", short: "Written off", tone: "critical" },
};

export const RISK_META: Record<RiskClassification, { label: string; tone: StatusTone }> = {
  low: { label: "Low risk", tone: "positive" },
  medium: { label: "Medium risk", tone: "info" },
  high: { label: "High risk", tone: "caution" },
  very_high: { label: "Very high risk", tone: "critical" },
};

export const SEVERITY_META: Record<Severity, { label: string; tone: StatusTone }> = {
  info: { label: "Info", tone: "info" },
  warning: { label: "Warning", tone: "caution" },
  critical: { label: "Critical", tone: "critical" },
};

export const REQUEST_STATUS_META: Record<RequestStatus, { label: string; tone: StatusTone }> = {
  pending_assessment: { label: "Pending assessment", tone: "info" },
  ready_for_review: { label: "Needs review", tone: "brand" },
  approved: { label: "Approved", tone: "positive" },
  modified_approved: { label: "Approved · modified", tone: "positive" },
  rejected: { label: "Rejected", tone: "critical" },
  not_eligible: { label: "Not eligible", tone: "neutral" },
  withdrawn: { label: "Withdrawn", tone: "neutral" },
};

export const APPROVAL_META: Record<ApprovalRecommendation, { label: string; tone: StatusTone }> = {
  approve: { label: "Approve", tone: "positive" },
  modify: { label: "Modify", tone: "info" },
  reject: { label: "Reject", tone: "critical" },
  not_eligible: { label: "Not eligible", tone: "neutral" },
};

export const CONFIDENCE_META: Record<ConfidenceLevel, { label: string; tone: StatusTone }> = {
  low: { label: "Low confidence", tone: "caution" },
  medium: { label: "Medium confidence", tone: "info" },
  high: { label: "High confidence", tone: "neutral" },
};

export const INSTALLMENT_META: Record<InstallmentStatus, { label: string; tone: StatusTone }> = {
  scheduled: { label: "Scheduled", tone: "neutral" },
  paid: { label: "Paid", tone: "positive" },
  partially_paid: { label: "Partial", tone: "caution" },
  missed: { label: "Missed", tone: "critical" },
  waived: { label: "Waived", tone: "info" },
};

export const LEDGER_META: Record<LedgerEventType, { label: string; tone: StatusTone }> = {
  disbursement: { label: "Disbursement", tone: "neutral" },
  payment_posted: { label: "Payment posted", tone: "positive" },
  payment_reversed: { label: "Payment reversed", tone: "caution" },
  waiver: { label: "Waiver", tone: "info" },
  write_off: { label: "Write-off", tone: "critical" },
};

export const EMPLOYEE_STATUS_META: Record<EmployeeStatus, { label: string; tone: StatusTone }> = {
  active: { label: "Active", tone: "positive" },
  inactive: { label: "Inactive", tone: "neutral" },
  archived: { label: "Archived", tone: "neutral" },
};

export const EMPLOYMENT_TYPE_LABEL: Record<EmploymentType, string> = {
  full_time: "Full-time", contract: "Contract", part_time: "Part-time",
};

export const OBLIGATION_LABEL: Record<ObligationType, string> = {
  prior_advance: "Velora advance", emi: "EMI", company_loan: "Company loan",
};

export const CONSENT_LABEL: Record<ConsentType, string> = {
  banking_data: "Banking data", bureau_data: "Credit bureau",
};

export const HISTORY_LABEL: Record<HistoryEventType, string> = {
  joined: "Joined", promotion: "Promotion", role_change: "Role change",
  compensation_change: "Compensation change", disciplinary: "Disciplinary", leave: "Leave / departure",
};
