/* ============================================================================
   Employee-facing status vocabulary. Plain, supportive language — never the
   employer's risk/servicing jargon. Each maps to a StatusTone so StatusPill
   pairs colour with an icon/dot + label (meaning never rides on colour alone).

   Keyed entirely on employee-OWNED unions (from ./types) — no employer imports
   here, so it is safe for the UI to consume directly. `StatusTone` is shared
   UI-tone vocabulary from the formatting layer, not employer domain data.
   ========================================================================== */

import type { StatusTone } from "@/lib/format";
import type {
  EmployeeAdvanceStatus, EmployeeRequestStatus, EmployeeRequestAction,
  EmployeeNotificationKind, DeductionStatus, EmployeeDocumentKind, ConsentStatus,
} from "./types";

export const ADVANCE_STATUS_META: Record<
  EmployeeAdvanceStatus,
  { label: string; tone: StatusTone }
> = {
  on_track: { label: "On track", tone: "positive" },
  payment_missed: { label: "Needs attention", tone: "caution" },
  fully_repaid: { label: "Fully repaid", tone: "positive" },
  closed: { label: "Closed", tone: "neutral" },
};

export const DEDUCTION_META: Record<DeductionStatus, { label: string; tone: StatusTone }> = {
  scheduled: { label: "Scheduled", tone: "neutral" },
  paid: { label: "Paid", tone: "positive" },
  partial: { label: "Partial", tone: "caution" },
  missed: { label: "Didn't clear", tone: "caution" },
  waived: { label: "Waived", tone: "info" },
};

export const EMP_REQUEST_STATUS_META: Record<
  EmployeeRequestStatus,
  { label: string; tone: StatusTone }
> = {
  received: { label: "Received", tone: "info" },
  under_review: { label: "Under review", tone: "info" },
  approved: { label: "Approved", tone: "positive" },
  offer_modified: { label: "Awaiting your response", tone: "brand" },
  not_approved: { label: "Not approved", tone: "neutral" },
  not_available: { label: "Not available", tone: "neutral" },
  withdrawn: { label: "Withdrawn", tone: "neutral" },
};

export const REQUEST_ACTION_META: Record<
  EmployeeRequestAction,
  { label: string; tone: StatusTone } | null
> = {
  none: null,
  accepted: { label: "You accepted", tone: "positive" },
  declined: { label: "You declined", tone: "neutral" },
  withdrawn: { label: "You withdrew", tone: "neutral" },
};

export const NOTIFICATION_META: Record<EmployeeNotificationKind, { tone: StatusTone }> = {
  offer_modified: { tone: "brand" },
  agreement_ready: { tone: "brand" },
  consent_expiring: { tone: "caution" },
  action_required: { tone: "caution" },
  request_approved: { tone: "positive" },
  request_rejected: { tone: "neutral" },
  disbursed: { tone: "positive" },
  deduction_tomorrow: { tone: "info" },
  payment_missed: { tone: "caution" },
  policy_updated: { tone: "info" },
  message_hr: { tone: "info" },
};

export const CONSENT_STATUS_META: Record<ConsentStatus, { label: string; tone: StatusTone }> = {
  granted: { label: "Granted", tone: "positive" },
  revoked: { label: "Revoked", tone: "neutral" },
  expired: { label: "Expired", tone: "caution" },
};

export const DOCUMENT_KIND_LABEL: Record<EmployeeDocumentKind, string> = {
  agreement: "Agreement",
  schedule: "Schedule",
  statement: "Statement",
  policy: "Policy",
  consent_record: "Consent record",
};
