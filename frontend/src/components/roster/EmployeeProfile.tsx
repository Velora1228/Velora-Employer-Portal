"use client";

import { useState } from "react";
import Link from "next/link";
import {
  ArrowLeft, Pencil, UserMinus, Archive, UserCheck, ExternalLink,
  UserPlus, TrendingUp, Shuffle, CircleDollarSign, AlertTriangle, LogOut,
} from "lucide-react";
import type { EmployeeProfile as Profile, EmployeeStatus, HistoryEventType } from "@/lib/types";
import type { LucideIcon } from "lucide-react";
import {
  currency, shortDate, EMPLOYEE_STATUS_META, EMPLOYMENT_TYPE_LABEL,
  OBLIGATION_LABEL, CONSENT_LABEL, HISTORY_LABEL, type StatusTone,
} from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { Button } from "@/components/ui/Button";
import s from "./roster.module.css";

const HISTORY_ICON: Record<HistoryEventType, { icon: LucideIcon; tone: StatusTone }> = {
  joined: { icon: UserPlus, tone: "positive" },
  promotion: { icon: TrendingUp, tone: "positive" },
  role_change: { icon: Shuffle, tone: "neutral" },
  compensation_change: { icon: CircleDollarSign, tone: "neutral" },
  disciplinary: { icon: AlertTriangle, tone: "caution" },
  leave: { icon: LogOut, tone: "critical" },
};

function initials(name: string) { return name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join(""); }

export function EmployeeProfileView({
  profile, canWrite, canManage, onEdit, onLifecycle, onBack,
}: {
  profile: Profile; canWrite: boolean; canManage: boolean;
  onEdit: (p: Profile) => void;
  onLifecycle: (id: string, status: EmployeeStatus) => void;
  onBack: () => void;
}) {
  const [confirm, setConfirm] = useState<null | { status: EmployeeStatus; label: string }>(null);
  const st = EMPLOYEE_STATUS_META[profile.status];
  const cur = (n: number) => currency(n);

  return (
    <div className={s.detail}>
      <button className={s.back} onClick={onBack}><ArrowLeft aria-hidden /> Back to roster</button>

      <div className={s.dHead}>
        <div className={s.dHeadTop}>
          <span className={s.dAvatar} aria-hidden>{initials(profile.name)}</span>
          <div className={s.dHeadMain}>
            <div className={s.dTitleRow}>
              <h2 className={s.dTitle}>{profile.name}</h2>
              <StatusPill tone={st.tone} dot>{st.label}</StatusPill>
            </div>
            <p className={s.dMeta}>{profile.external_id} · {profile.job_role} · {profile.department} · {profile.work_location}</p>
            <div className={s.dBadges}>
              <StatusPill tone="neutral">{EMPLOYMENT_TYPE_LABEL[profile.employment_type]}</StatusPill>
              {profile.probation_status === "on_probation" && <StatusPill tone="info">On probation</StatusPill>}
              {profile.notice_flag && <StatusPill tone="caution">Notice flagged</StatusPill>}
              {profile.resignation_date && <StatusPill tone="caution">Resigning {shortDate(profile.resignation_date)}</StatusPill>}
              {profile.contract_end_date && <StatusPill tone="caution">Contract ends {shortDate(profile.contract_end_date)}</StatusPill>}
              {profile.active_advances > 0 && <StatusPill tone="brand" dot>{profile.active_advances} active advance{profile.active_advances > 1 ? "s" : ""}</StatusPill>}
            </div>
          </div>
        </div>

        {confirm ? (
          <div className={s.confirm} style={{ marginTop: "var(--space-md)" }}>
            <p className={s.confirmText}>{confirm.label} <strong>{profile.name}</strong>? {confirm.status === "archived" ? "Archived employees are hidden from the active roster." : "Deactivated employees can’t receive new advances."}</p>
            <div className={s.confirmButtons}>
              <Button variant={confirm.status === "archived" ? "danger" : "primary"} onClick={() => { onLifecycle(profile.employee_id, confirm.status); setConfirm(null); }}>Confirm</Button>
              <Button variant="ghost" onClick={() => setConfirm(null)}>Cancel</Button>
            </div>
          </div>
        ) : (canWrite || canManage) ? (
          <div className={s.dActions}>
            {canWrite && <Button variant="secondary" icon={Pencil} onClick={() => onEdit(profile)}>Edit</Button>}
            {canManage && profile.status === "active" && <Button variant="secondary" icon={UserMinus} onClick={() => setConfirm({ status: "inactive", label: "Deactivate" })}>Deactivate</Button>}
            {canManage && profile.status !== "active" && <Button variant="secondary" icon={UserCheck} onClick={() => onLifecycle(profile.employee_id, "active")}>Reactivate</Button>}
            {canManage && profile.status !== "archived" && <Button variant="danger" icon={Archive} onClick={() => setConfirm({ status: "archived", label: "Archive" })}>Archive</Button>}
          </div>
        ) : null}
      </div>

      {/* Employment data */}
      <div className={s.section}>
        <p className={s.sectionTitle}>Employment data</p>
        <div className={s.dataGrid}>
          <Pair label="Date joined" value={shortDate(profile.date_of_joining)} />
          <Pair label="Employment type" value={EMPLOYMENT_TYPE_LABEL[profile.employment_type]} />
          <Pair label="Gross salary" value={`${cur(profile.gross_salary)}/yr`} num />
          <Pair label="Net salary" value={`${cur(profile.net_salary)}/yr`} num />
          <Pair label="Fixed / variable" value={`${profile.fixed_variable_split.fixed}% / ${profile.fixed_variable_split.variable}%`} num />
          <Pair label="Probation" value={profile.probation_status === "on_probation" ? "On probation" : profile.probation_status === "passed" ? "Passed" : "N/A"} tone={profile.probation_status === "on_probation" ? "caution" : undefined} />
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
              <div className={s.obRow} key={o.obligation_id}>
                <div className={s.obMain}>
                  <span className={s.obType}>
                    {OBLIGATION_LABEL[o.obligation_type]}
                    <StatusPill tone={o.status === "active" ? "info" : "neutral"} dot>{o.status}</StatusPill>
                    {o.source_recommendation_id && (
                      <Link className={s.obLink} href={`/advances?advance=${o.source_recommendation_id}`} style={{ display: "inline-flex", alignItems: "center", gap: 2 }}>
                        View advance <ExternalLink size={12} aria-hidden />
                      </Link>
                    )}
                  </span>
                  <span className={s.obSub}>{cur(o.monthly_deduction)}/mo deduction</span>
                </div>
                <span className={s.obAmount} data-numeric>{cur(o.outstanding_balance)}</span>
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
              <div className={s.consent} key={c.consent_type}>
                <div className={s.consentMain}>
                  <span className={s.consentType}>{CONSENT_LABEL[c.consent_type]}</span>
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
        <div className={s.timeline}>
          {[...profile.history].sort((a, b) => b.event_date.localeCompare(a.event_date)).map((h) => {
            const meta = HISTORY_ICON[h.event_type];
            const Icon = meta.icon;
            return (
              <div className={s.event} key={h.event_id}>
                <span className={s.eventRail} aria-hidden><span className={s.eventDot} data-tone={meta.tone}><Icon strokeWidth={2} /></span><span className={s.eventLine} /></span>
                <div className={s.eventBody}>
                  <span className={s.eventLabel}>{HISTORY_LABEL[h.event_type]}</span>
                  <p className={s.eventDetail}>{h.detail}</p>
                  <span className={s.eventDate}>{shortDate(h.event_date)}</span>
                </div>
              </div>
            );
          })}
        </div>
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
