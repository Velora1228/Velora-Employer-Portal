/* ============================================================================
   Roster view-model — the wire→view boundary for the employer roster (F1).

   This is the portal-owned mapping layer the architecture reserves for surfaces
   that need a REAL transform (not just a rename). The employee contract diverges
   from the backend in several ways this file is the single place to reconcile:

     · id / employee_external_id           → renamed to id / external_id
     · gross_salary / net_salary (Decimal) → parsed from string|number to number
     · probation_status (bool)             → on_probation
     · consent_type (banking|credit_bureau)→ remapped to the frontend labels
     · history event_type (free-form str)  → guarded to a known icon key or "other"
     · details_json (arbitrary dict)       → flattened to a display string

   Path A (pseudonymous): the backend carries NO employee display name, and we do
   not invent one — the roster identifies people by external_id. Fields with no
   backend source (fixed_variable_split, active_advances) are intentionally
   absent here rather than faked; active_advances returns with the advances
   domain (F3).
   ========================================================================== */

import type {
  EmployeeStatus, EmploymentType, ObligationType, ConsentType, HistoryEventType,
} from "@/lib/types";
import { CONSENT_LABEL, HISTORY_LABEL } from "@/lib/format";

/* ---- Wire shapes (exactly what the backend returns) --------------------- */

export interface EmployeeWire {
  id: string;
  company_id: string;
  employee_external_id: string;
  date_of_joining: string;
  employment_type: EmploymentType;
  status: EmployeeStatus;
  job_role: string | null;
  department: string | null;
  work_location: string | null;
  contract_end_date: string | null;
  probation_status: boolean;
  notice_flag: boolean;
  resignation_date: string | null;
  gross_salary: string | number | null;
  net_salary: string | number | null;
  created_at: string;
  updated_at: string;
}

export interface EmployeePageWire {
  items: EmployeeWire[];
  next_cursor: string | null;
}

export interface ObligationWire {
  id: string;
  obligation_type: ObligationType;
  status: "active" | "closed";
  outstanding_balance: string | number | null;
  monthly_deduction: string | number | null;
}

export interface ConsentWire {
  id: string;
  consent_type: string;
  granted_at: string;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface HistoryWire {
  id: string;
  event_type: string;
  event_date: string;
  details_json: Record<string, unknown> | null;
  created_at: string;
}

export interface EmployeeProfileWire {
  employee: EmployeeWire;
  obligations: ObligationWire[];
  consents: ConsentWire[];
  history: HistoryWire[];
}

/* ---- View shapes (what the roster UI consumes) -------------------------- */

export interface RosterEmployee {
  id: string;
  external_id: string;
  job_role: string | null;
  department: string | null;
  work_location: string | null;
  employment_type: EmploymentType;
  status: EmployeeStatus;
  date_of_joining: string;
  gross_salary: number | null;
  net_salary: number | null;
  contract_end_date: string | null;
  on_probation: boolean;
  notice_flag: boolean;
  resignation_date: string | null;
}

export interface RosterObligation {
  id: string;
  obligation_type: ObligationType;
  status: "active" | "closed";
  outstanding_balance: number | null;
  monthly_deduction: number | null;
}

export type ConsentStatus = "granted" | "revoked" | "expired";

export interface RosterConsent {
  id: string;
  label: string;
  status: ConsentStatus;
  granted_at: string;
  expires_at: string | null;
}

export type HistoryIconKey = HistoryEventType | "other";

export interface RosterHistoryEvent {
  id: string;
  iconKey: HistoryIconKey;
  label: string;
  detail: string;
  event_date: string;
}

export interface RosterProfile extends RosterEmployee {
  obligations: RosterObligation[];
  consents: RosterConsent[];
  history: RosterHistoryEvent[];
}

/* ---- Helpers ------------------------------------------------------------ */

/** Decimal fields arrive as a JSON string (Pydantic) or number; empty/absent
    stays null so the UI can render it honestly ("Not yet observed"), never 0. */
function num(v: string | number | null | undefined): number | null {
  if (v === null || v === undefined || v === "") return null;
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? n : null;
}

function humanize(raw: string): string {
  const s = raw.replace(/_/g, " ").trim();
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : raw;
}

/* Backend ConsentType enum values differ from the frontend's; reconcile here. */
const CONSENT_TYPE_TO_FE: Record<string, ConsentType> = {
  banking: "banking_data",
  credit_bureau: "bureau_data",
};

function consentLabel(raw: string): string {
  const fe = CONSENT_TYPE_TO_FE[raw];
  return fe ? CONSENT_LABEL[fe] : humanize(raw);
}

function consentStatus(c: ConsentWire, now: Date): ConsentStatus {
  if (c.revoked_at) return "revoked";
  if (c.expires_at && new Date(c.expires_at).getTime() < now.getTime()) return "expired";
  return "granted";
}

const KNOWN_HISTORY: readonly string[] = [
  "joined", "promotion", "role_change", "compensation_change", "disciplinary", "leave",
];

/** history event_type is a free-form backend string; map known ones to their
    icon/label, and fall back to a neutral "other" for anything unrecognised so
    the timeline can never crash on an unexpected value. */
function toHistoryEvent(h: HistoryWire): RosterHistoryEvent {
  const known = KNOWN_HISTORY.includes(h.event_type);
  const iconKey: HistoryIconKey = known ? (h.event_type as HistoryEventType) : "other";
  const label = known ? HISTORY_LABEL[h.event_type as HistoryEventType] : humanize(h.event_type);
  return { id: h.id, iconKey, label, detail: detailFromJson(h.details_json), event_date: h.event_date };
}

function detailFromJson(j: Record<string, unknown> | null): string {
  if (!j) return "";
  for (const k of ["detail", "note", "description", "summary"]) {
    const v = j[k];
    if (typeof v === "string" && v.trim()) return v;
  }
  const parts = Object.entries(j)
    .filter(([, v]) => v !== null && v !== undefined && v !== "")
    .map(([k, v]) => `${humanize(k)}: ${String(v)}`);
  return parts.join(" · ");
}

/* ---- Mappers ------------------------------------------------------------ */

export function toRosterEmployee(e: EmployeeWire): RosterEmployee {
  return {
    id: e.id,
    external_id: e.employee_external_id,
    job_role: e.job_role ?? null,
    department: e.department ?? null,
    work_location: e.work_location ?? null,
    employment_type: e.employment_type,
    status: e.status,
    date_of_joining: e.date_of_joining,
    gross_salary: num(e.gross_salary),
    net_salary: num(e.net_salary),
    contract_end_date: e.contract_end_date ?? null,
    on_probation: e.probation_status,
    notice_flag: e.notice_flag,
    resignation_date: e.resignation_date ?? null,
  };
}

export function toRosterProfile(p: EmployeeProfileWire, now: Date): RosterProfile {
  return {
    ...toRosterEmployee(p.employee),
    obligations: p.obligations.map((o) => ({
      id: o.id,
      obligation_type: o.obligation_type,
      status: o.status,
      outstanding_balance: num(o.outstanding_balance),
      monthly_deduction: num(o.monthly_deduction),
    })),
    consents: p.consents.map((c) => ({
      id: c.id,
      label: consentLabel(c.consent_type),
      status: consentStatus(c, now),
      granted_at: c.granted_at,
      expires_at: c.expires_at ?? null,
    })),
    history: p.history.map(toHistoryEvent),
  };
}
