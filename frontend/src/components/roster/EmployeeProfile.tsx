"use client";

import {
  ArrowLeft, UserPlus, TrendingUp, Shuffle, CircleDollarSign,
  AlertTriangle, LogOut, Clock,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import {
  currency, shortDate, NOT_OBSERVED,
  EMPLOYEE_STATUS_META, EMPLOYMENT_TYPE_LABEL, OBLIGATION_LABEL, type StatusTone,
} from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import type { HistoryIconKey, RosterProfile } from "./viewmodel";
import s from "./roster.module.css";

const HISTORY_ICON: Record<HistoryIconKey, { icon: LucideIcon; tone: StatusTone }> = {
  joined: { icon: UserPlus, tone: "positive" },
  promotion: { icon: TrendingUp, tone: "positive" },
  role_change: { icon: Shuffle, tone: "neutral" },
  compensation_change: { icon: CircleDollarSign, tone: "neutral" },
  disciplinary: { icon: AlertTriangle, tone: "caution" },
  leave: { icon: LogOut, tone: "critical" },
  other: { icon: Clock, tone: "neutral" },
};

/** Two initial-ish glyph characters from the external id (Path A: no name). */
function idGlyph(externalId: string): string {
  return externalId.replace(/[^a-zA-Z0-9]/g, "").slice(0, 2).toUpperCase() || "—";
}

function moneyPerYear(value: number | null): string {
  return value === null ? NOT_OBSERVED : `${currency(value)}/yr`;
}

function money(value: number | null): string {
  return value === null ? NOT_OBSERVED : currency(value);
}

function metaLine(p: RosterProfile): string {
  return [p.job_role, p.department, p.work_location].filter(Boolean).join(" · ") || "—";
}

export function EmployeeProfileView({
  profile, onBack,
}: {
  profile: RosterProfile;
  onBack: () => void;
}) {
  const st = EMPLOYEE_STATUS_META[profile.status];

  return (
    <div className={s.detail}>
      <button className={s.back} onClick={onBack}><ArrowLeft aria-hidden /> Back to roster</button>

      <div className={s.dHead}>
        <div className={s.dHeadTop}>
          <span className={s.dAvatar} aria-hidden>{idGlyph(profile.external_id)}</span>
          <div className={s.dHeadMain}>
            <div className={s.dTitleRow}>
              <h2 className={s.dTitle}>{profile.external_id}</h2>
              <StatusPill tone={st.tone} dot>{st.label}</StatusPill>
            </div>
            <p className={s.dMeta}>{metaLine(profile)}</p>
            <div className={s.dBadges}>
              <StatusPill tone="neutral">{EMPLOYMENT_TYPE_LABEL[profile.employment_type]}</StatusPill>
              {profile.on_probation && <StatusPill tone="info">On probation</StatusPill>}
              {profile.notice_flag && <StatusPill tone="caution">Notice flagged</StatusPill>}
              {profile.resignation_date && <StatusPill tone="caution">Resigning {shortDate(profile.resignation_date)}</StatusPill>}
              {profile.contract_end_date && <StatusPill tone="caution">Contract ends {shortDate(profile.contract_end_date)}</StatusPill>}
            </div>
          </div>
        </div>
      </div>

      {/* Employment data */}
      <div className={s.section}>
        <p className={s.sectionTitle}>Employment data</p>
        <div className={s.dataGrid}>
          <Pair label="Date joined" value={shortDate(profile.date_of_joining)} />
          <Pair label="Employment type" value={EMPLOYMENT_TYPE_LABEL[profile.employment_type]} />
          <Pair label="Gross salary" value={moneyPerYear(profile.gross_salary)} num muted={profile.gross_salary === null} />
          <Pair label="Net salary" value={moneyPerYear(profile.net_salary)} num muted={profile.net_salary === null} />
          <Pair label="Probation" value={profile.on_probation ? "On probation" : "Passed"} tone={profile.on_probation ? "caution" : undefined} />
          <Pair label="Contract end" value={profile.contract_end_date ? shortDate(profile.contract_end_date) : "—"} muted={!profile.contract_end_date} tone={profile.contract_end_date ? "caution" : undefined} />
          <Pair label="Notice period" value={profile.notice_flag ? "Flagged" : "No"} tone={profile.notice_flag ? "caution" : undefined} />
          <Pair label="Resignation" value={profile.resignation_date ? shortDate(profile.resignation_date) : "—"} muted={!profile.resignation_date} tone={profile.resignation_date ? "caution" : undefined} />
        </div>
      </div>

      {/* Obligations */}
      <div className={s.section}>
        <p className={s.sectionTitle}>Financial obligations</p>
        {profile.obligations.length === 0 ? (
          <p className={s.emptyLine}>No recorded obligations.</p>
        ) : (
          <div className={s.obList}>
            {profile.obligations.map((o) => (
              <div className={s.obRow} key={o.id}>
                <div className={s.obMain}>
                  <span className={s.obType}>
                    {OBLIGATION_LABEL[o.obligation_type]}
                    <StatusPill tone={o.status === "active" ? "info" : "neutral"} dot>{o.status}</StatusPill>
                  </span>
                  <span className={s.obSub}>{money(o.monthly_deduction)}{o.monthly_deduction !== null ? "/mo deduction" : ""}</span>
                </div>
                <span className={s.obAmount} data-numeric>{money(o.outstanding_balance)}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Consents */}
      <div className={s.section}>
        <p className={s.sectionTitle}>Consents</p>
        {profile.consents.length === 0 ? (
          <p className={s.emptyLine}>No consent records.</p>
        ) : (
          <div className={s.consentGrid}>
            {profile.consents.map((c) => (
              <div className={s.consent} key={c.id}>
                <div className={s.consentMain}>
                  <span className={s.consentType}>{c.label}</span>
                  <span className={s.consentDate}>{c.expires_at ? `Expires ${shortDate(c.expires_at)}` : "No expiry"}</span>
                </div>
                <StatusPill tone={c.status === "granted" ? "positive" : c.status === "expired" ? "caution" : "critical"} dot>{c.status}</StatusPill>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* History */}
      <div className={s.section}>
        <p className={s.sectionTitle}>Employment history</p>
        {profile.history.length === 0 ? (
          <p className={s.emptyLine}>No recorded history.</p>
        ) : (
          <div className={s.timeline}>
            {[...profile.history].sort((a, b) => b.event_date.localeCompare(a.event_date)).map((h) => {
              const meta = HISTORY_ICON[h.iconKey];
              const Icon = meta.icon;
              return (
                <div className={s.event} key={h.id}>
                  <span className={s.eventRail} aria-hidden><span className={s.eventDot} data-tone={meta.tone}><Icon strokeWidth={2} /></span><span className={s.eventLine} /></span>
                  <div className={s.eventBody}>
                    <span className={s.eventLabel}>{h.label}</span>
                    {h.detail && <p className={s.eventDetail}>{h.detail}</p>}
                    <span className={s.eventDate}>{shortDate(h.event_date)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

function Pair({ label, value, num, tone, muted }: { label: string; value: string; num?: boolean; tone?: StatusTone; muted?: boolean }) {
  return (
    <div className={s.pair}>
      <span className={s.pairLabel}>{label}</span>
      <span className={s.pairValue} data-num={num || undefined} data-tone={tone} data-muted={muted || undefined}>{value}</span>
    </div>
  );
}
