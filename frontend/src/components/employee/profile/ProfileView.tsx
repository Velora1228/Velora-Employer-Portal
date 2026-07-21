"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Briefcase, Wallet, Landmark, Phone, ShieldCheck, BellRing, Lock, Info, CircleCheck,
  TriangleAlert, RotateCw, PencilLine,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { StatusPill } from "@/components/ui/StatusPill";
import { Skeleton } from "@/components/ui/Skeleton";
import { currency, shortDate } from "@/lib/format";
import { CURRENCY, LOCALE, NOW } from "@/lib/employee/fixtures";
import { CONSENT_STATUS_META } from "@/lib/employee/labels";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeProfile } from "@/components/employee/hooks";
import type { EmergencyContact, ConsentStatus, EmployeeConsentView, NotificationPref } from "@/lib/employee/types";
import s from "./profile.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}
function tenure(months: number) {
  const y = Math.floor(months / 12), m = months % 12;
  const parts = [];
  if (y) parts.push(`${y} year${y > 1 ? "s" : ""}`);
  if (m) parts.push(`${m} month${m > 1 ? "s" : ""}`);
  return parts.join(" ") || "Less than a month";
}

function Switch({ checked, disabled, onChange, label }: { checked: boolean; disabled?: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} disabled={disabled}
      data-on={checked} className={s.switch} onClick={() => onChange(!checked)}>
      <span className={s.knob} aria-hidden />
    </button>
  );
}

export function ProfileView() {
  const { uiState, reload, scenario, stale, employee } = useEmployee();
  const { data } = useEmployeeProfile();
  const router = useRouter();

  const [contact, setContact] = useState<EmergencyContact | null>(data.emergency_contact);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<EmergencyContact>({ name: "", relationship: "", phone: "" });
  const [contactSaved, setContactSaved] = useState(false);
  const [consentStatus, setConsentStatus] = useState<Record<string, ConsentStatus>>({});
  const [prefs, setPrefs] = useState<Record<string, { email: boolean; in_app: boolean }>>({});

  useEffect(() => {
    setContact(data.emergency_contact);
    setEditing(false);
    setContactSaved(false);
    setConsentStatus(Object.fromEntries(data.consents.map((c) => [c.type, c.status])));
    setPrefs(Object.fromEntries(data.notification_prefs.map((p) => [p.group, { email: p.email, in_app: p.in_app }])));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scenario, stale]);

  if (uiState === "error") {
    return (
      <div className={s.page}>
        <div className={s.center}>
          <span className={s.centerIcon}><TriangleAlert aria-hidden /></span>
          <div>
            <p className={s.centerTitle}>We couldn’t load this right now</p>
            <p className={s.centerText}>Your data is safe — this is a display error, not a problem with your account. Please try again.</p>
          </div>
          <Button variant="secondary" icon={RotateCw} onClick={reload}>Try again</Button>
        </div>
      </div>
    );
  }
  if (uiState === "loading") {
    return (
      <div className={s.page} aria-busy="true">
        <div className={s.intro}><Skeleton width="10rem" height="1.4rem" /><Skeleton width="26rem" height="1rem" /></div>
        <Skeleton width="100%" height="10rem" radius="var(--radius-xl)" />
        <Skeleton width="100%" height="14rem" radius="var(--radius-xl)" />
      </div>
    );
  }

  const consentOf = (c: EmployeeConsentView) => consentStatus[c.type] ?? c.status;
  const prefOf = (p: NotificationPref) => prefs[p.group] ?? { email: p.email, in_app: p.in_app };
  const setPref = (group: string, channel: "email" | "in_app", val: boolean, base: { email: boolean; in_app: boolean }) =>
    setPrefs((prev) => ({ ...prev, [group]: { ...(prev[group] ?? base), [channel]: val } }));

  const daysUntil = (iso: string | null) =>
    iso ? Math.ceil((new Date(`${iso}T00:00:00`).getTime() - NOW.getTime()) / 86_400_000) : null;

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Profile</h2>
        <p className={s.introSub}>Your details and preferences. Your employer keeps your employment and pay information up to date.</p>
      </div>

      <div className={s.identity}>
        <span className={s.avatar} aria-hidden>{initials(employee.name)}</span>
        <div>
          <div className={s.identityName}>{employee.name}</div>
          <div className={s.identityMeta}>{employee.job_role} · {employee.department}</div>
        </div>
      </div>

      <div className={s.grid}>
        {/* Employment */}
        <Widget title="Employment" icon={Briefcase}>
          <div className={s.rows}>
            <Row label="Role" value={employee.job_role} />
            <Row label="Department" value={employee.department} />
            <Row label="Location" value={employee.work_location} />
            <Row label="Employment type" value={employee.employment_type_label} />
            <Row label="Joined" value={shortDate(employee.date_of_joining, LOCALE)} />
            <Row label="Time with company" value={tenure(employee.tenure_months)} />
          </div>
          <p className={s.managed}><Info aria-hidden />Managed by your employer. If something looks wrong, <button className={s.inlineLink} onClick={() => router.push("/employee/help")}>contact HR</button>.</p>
        </Widget>

        {/* Pay */}
        <Widget title="Pay" icon={Wallet}>
          <div className={s.rows}>
            <Row label="Take-home (monthly)" value={fmt(employee.net_monthly)} />
            <Row label="Gross (annual)" value={fmt(employee.gross_annual)} />
            <Row label="Pay cycle" value="Monthly" />
            <Row label="Next payday" value={shortDate(employee.next_payday, LOCALE)} />
          </div>
          <p className={s.managed}><Info aria-hidden />As recorded by your employer’s payroll.</p>
        </Widget>

        {/* Bank */}
        <Widget title="Where your advance is paid" icon={Landmark}>
          <div className={s.rows}>
            <Row label="Bank account" value={`•••• ${data.bank_last4}`} />
          </div>
          <p className={s.managed}><Lock aria-hidden />For your security, changes to your bank details go through your HR team. <button className={s.inlineLink} onClick={() => router.push("/employee/help")}>Request a change</button>.</p>
        </Widget>

        {/* Emergency contact */}
        <Widget title="Emergency contact" icon={Phone}>
          {editing ? (
            <>
              <div className={s.field}><label className={s.fieldLabel} htmlFor="ec-name">Name</label>
                <input id="ec-name" className={s.input} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
              <div className={s.field}><label className={s.fieldLabel} htmlFor="ec-rel">Relationship</label>
                <input id="ec-rel" className={s.input} value={form.relationship} onChange={(e) => setForm({ ...form, relationship: e.target.value })} /></div>
              <div className={s.field}><label className={s.fieldLabel} htmlFor="ec-phone">Phone</label>
                <input id="ec-phone" className={s.input} inputMode="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
              <div className={s.formActions}>
                <Button variant="primary" disabled={!form.name.trim() || !form.phone.trim()} onClick={() => { setContact({ ...form }); setEditing(false); setContactSaved(true); }}>Save</Button>
                <Button variant="ghost" onClick={() => setEditing(false)}>Cancel</Button>
              </div>
            </>
          ) : contact ? (
            <>
              <div className={s.rows}>
                <Row label="Name" value={contact.name} />
                <Row label="Relationship" value={contact.relationship || "—"} />
                <Row label="Phone" value={contact.phone} />
              </div>
              <div className={s.formActions}>
                <Button variant="secondary" size="sm" icon={PencilLine} onClick={() => { setForm(contact); setEditing(true); setContactSaved(false); }}>Edit</Button>
              </div>
              {contactSaved && <p className={s.savedNote}><CircleCheck aria-hidden />Saved — preview only, not yet stored.</p>}
            </>
          ) : (
            <>
              <p className={s.emptyContact}>Add someone we can reach in an emergency. This is yours to manage.</p>
              <div className={s.formActions}>
                <Button variant="secondary" size="sm" onClick={() => { setForm({ name: "", relationship: "", phone: "" }); setEditing(true); }}>Add emergency contact</Button>
              </div>
            </>
          )}
        </Widget>
      </div>

      {/* Consent */}
      <div id="consent" className={s.anchor}>
        <Widget title="Data &amp; consent" icon={ShieldCheck}>
          {data.consents.map((c) => {
            const status = consentOf(c);
            const meta = CONSENT_STATUS_META[status];
            const expDays = daysUntil(c.expires_at);
            const revoked = status === "revoked";
            return (
              <div key={c.type} className={s.consentItem}>
                <div className={s.consentTop}>
                  <span className={s.consentNameRow}>
                    <span className={s.consentName}>{c.label}</span>
                    <StatusPill tone={meta.tone} dot>{meta.label}</StatusPill>
                  </span>
                  <Button variant={revoked ? "primary" : "secondary"} size="sm"
                    onClick={() => setConsentStatus((p) => ({ ...p, [c.type]: revoked ? "granted" : "revoked" }))}>
                    {revoked ? "Grant access" : "Revoke access"}
                  </Button>
                </div>
                <p className={s.consentPurpose}>{c.purpose}</p>
                <p className={s.consentDates}>
                  {c.granted_at ? `Granted ${shortDate(c.granted_at, LOCALE)}` : "Not granted"}
                  {status === "granted" && c.expires_at ? ` · Renews ${shortDate(c.expires_at, LOCALE)}` : ""}
                  {status === "granted" && expDays !== null && expDays <= 30 ? ` · Expires in ${expDays} day${expDays === 1 ? "" : "s"}` : ""}
                </p>
                {revoked && c.type === "banking_data" && (
                  <p className={s.consentEffect}><TriangleAlert aria-hidden />Without this, we can’t assess new advance requests until you grant it again. Your current advance isn’t affected.</p>
                )}
              </div>
            );
          })}
        </Widget>
      </div>

      {/* Notification preferences */}
      <div id="preferences" className={s.anchor}>
        <Widget title="Notification preferences" icon={BellRing}>
          {data.notification_prefs.map((p) => {
            const val = prefOf(p);
            return (
              <div key={p.group} className={s.pref}>
                <div className={s.prefBody}>
                  <div className={s.prefLabel}>{p.label}</div>
                  <div className={s.prefDesc}>{p.description}</div>
                </div>
                {p.locked ? (
                  <span className={s.lockedTag}><Lock aria-hidden />Always on</span>
                ) : (
                  <div className={s.prefToggles}>
                    <span className={s.toggleWrap}>
                      <Switch checked={val.email} onChange={(v) => setPref(p.group, "email", v, { email: p.email, in_app: p.in_app })} label={`${p.label} — email`} />
                      <span className={s.toggleCap}>Email</span>
                    </span>
                    <span className={s.toggleWrap}>
                      <Switch checked={val.in_app} onChange={(v) => setPref(p.group, "in_app", v, { email: p.email, in_app: p.in_app })} label={`${p.label} — in-app`} />
                      <span className={s.toggleCap}>In-app</span>
                    </span>
                  </div>
                )}
              </div>
            );
          })}
        </Widget>
      </div>

      {/* Sign-in & security */}
      <Widget title="Sign-in &amp; security" icon={Lock}>
        <p className={s.secNote}>
          <ShieldCheck aria-hidden />
          <span>Your sign-in is managed through your employer. To change your password or set up two-step verification, use your company account. Velora never stores your password.</span>
        </p>
      </Widget>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className={s.row}>
      <span className={s.rowLabel}>{label}</span>
      <span className={s.rowValue} data-numeric>{value}</span>
    </div>
  );
}
