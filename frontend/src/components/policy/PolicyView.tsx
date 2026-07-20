"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, FilePlus2, GitCommitVertical, Info, User, CalendarDays, ServerCrash, RotateCw, ShieldCheck } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { getPolicyData } from "@/lib/fixtures";
import type { PolicyVersion } from "@/lib/types";
import { can } from "@/lib/permissions";
import { currency, percent, shortDate } from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { Modal } from "@/components/ui/Modal";
import s from "./policy.module.css";

export function PolicyView() {
  const { scenario, stale, uiState, tenant, viewer, now, reload } = usePortal();
  const base = useMemo(() => getPolicyData(scenario, stale), [scenario, stale]);
  const canManage = can(viewer, "policy:manage");

  const [versions, setVersions] = useState<PolicyVersion[]>(base.versions);
  const [selected, setSelected] = useState<number | null>(null);
  const [view, setView] = useState<"list" | "detail">("list");
  const [publishing, setPublishing] = useState(false);

  useEffect(() => { setVersions(base.versions); setSelected(base.versions.find((v) => v.is_active)?.version ?? base.versions[0]?.version ?? null); }, [base.versions]);

  const current = versions.find((v) => v.version === selected) ?? versions[0] ?? null;
  const activeVersion = versions.find((v) => v.is_active) ?? null;

  const publish = (next: PolicyVersion) => {
    const today = now.toISOString().slice(0, 10);
    setVersions((prev) => [next, ...prev.map((v) => v.is_active ? { ...v, is_active: false, effective_to: today } : v)]);
    setSelected(next.version);
    setPublishing(false);
    setView("detail");
  };

  if (uiState === "error") {
    return (
      <div className={s.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}><ServerCrash aria-hidden strokeWidth={2} /></span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load the policy</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }
  if (uiState === "loading" || !current) {
    return (
      <div className={s.page}>
        <div className={s.intro}><Skeleton width="14rem" height="1.3rem" /><Skeleton width="28rem" height="0.9rem" /></div>
        <div className={s.layout}>
          <Skeleton height="14rem" radius="var(--radius-lg)" />
          <Skeleton height="26rem" radius="var(--radius-lg)" />
        </div>
      </div>
    );
  }

  return (
    <div className={s.page}>
      <div className={s.headRow}>
        <div className={s.intro}>
          <h2 className={s.introTitle}>Advance policy</h2>
          <p className={s.introSub}>The rules the recommendation engine enforces for {tenant.name}. Each version is immutable — publishing a change supersedes the prior version and starts a new, auditable record.</p>
        </div>
        {canManage && <Button variant="primary" icon={FilePlus2} onClick={() => setPublishing(true)}>Publish new version</Button>}
      </div>

      <div className={s.layout} data-view={view}>
        <div className={s.listPane}>
          <p className={s.histTitle}>Version history</p>
          <div className={s.list} role="listbox" aria-label="Policy versions">
            {versions.map((v) => (
              <button key={v.version} className={s.vRow} role="option" aria-selected={v.version === current.version}
                aria-current={v.version === current.version} onClick={() => { setSelected(v.version); setView("detail"); }}>
                <span className={s.vTop}>
                  <span className={s.vName}>Version {v.version}</span>
                  <StatusPill tone={v.is_active ? "positive" : "neutral"} dot>{v.is_active ? "Active" : "Superseded"}</StatusPill>
                </span>
                <span className={s.vDates}>{shortDate(v.effective_from)} – {v.effective_to ? shortDate(v.effective_to) : "present"}</span>
                <span className={s.vSummary}>{v.change_summary}</span>
              </button>
            ))}
          </div>
        </div>

        <div className={s.detailPane}>
          <PolicyDetail version={current} tenant={tenant} onBack={() => setView("list")} />
        </div>
      </div>

      {canManage && activeVersion && (
        <Modal open={publishing} onClose={() => setPublishing(false)} title="Publish new policy version"
          description={`Compose a new version based on the active v${activeVersion.version}. It takes effect immediately and supersedes the current policy.`} size="lg">
          <PublishForm baseVersion={activeVersion} nextVersion={Math.max(...versions.map((v) => v.version)) + 1}
            createdBy={viewer.name} effectiveFrom={now.toISOString().slice(0, 10)} tenant={tenant}
            onPublish={publish} onCancel={() => setPublishing(false)} />
        </Modal>
      )}
    </div>
  );
}

function Pair({ label, value, desc, muted }: { label: string; value: string; desc?: string; muted?: boolean }) {
  return (
    <div className={s.pair}>
      <span className={s.pairLabel}>{label}</span>
      <span className={s.pairValue} data-muted={muted || undefined}>{value}</span>
      {desc && <span className={s.pairDesc}>{desc}</span>}
    </div>
  );
}

function PolicyDetail({ version: v, tenant, onBack }: { version: PolicyVersion; tenant: { currency: string; locale: string }; onBack: () => void }) {
  const cur = (n: number) => currency(n, tenant.currency, tenant.locale);
  return (
    <div className={s.detail}>
      <button className={s.back} onClick={onBack}><ArrowLeft aria-hidden /> Back to versions</button>
      <div className={s.dHead}>
        <div className={s.dTitleRow}>
          <h3 className={s.dTitle}>Version {v.version}</h3>
          <StatusPill tone={v.is_active ? "positive" : "neutral"} dot>{v.is_active ? "Active" : "Superseded"}</StatusPill>
        </div>
        <p className={s.dMeta}>Effective {shortDate(v.effective_from)} – {v.effective_to ? shortDate(v.effective_to) : "present"} · published by {v.created_by}</p>
        <div className={s.changeCallout}>
          <Info aria-hidden />
          <p className={s.changeText}>{v.change_summary}</p>
        </div>
      </div>

      <div className={s.section}>
        <p className={s.sectionTitle}>Advance limits</p>
        <div className={s.pairs}>
          <Pair label="Maximum advance" value={cur(v.max_advance_amount)} desc="Hard cap on any single advance." />
          <Pair label="Share of monthly net" value={percent(v.max_advance_pct_of_salary, 0)} desc="Advance may not exceed this share of monthly net pay." />
        </div>
      </div>

      <div className={s.section}>
        <p className={s.sectionTitle}>Eligibility</p>
        <div className={s.pairs}>
          <Pair label="Minimum tenure" value={`${v.min_tenure_months} months`} desc="Employees must have served at least this long." />
          <Pair label="Concurrent advances" value={String(v.max_concurrent_advances)} desc="Maximum active advances per employee." />
          <div className={s.pair}>
            <span className={s.pairLabel}>Restricted roles</span>
            {v.role_restrictions.length ? (
              <span className={s.chipRow}>{v.role_restrictions.map((r) => <StatusPill key={r} tone="neutral">{r}</StatusPill>)}</span>
            ) : <span className={s.pairValue} data-muted>None</span>}
          </div>
          <div className={s.pair}>
            <span className={s.pairLabel}>Restricted departments</span>
            {v.department_restrictions.length ? (
              <span className={s.chipRow}>{v.department_restrictions.map((d) => <StatusPill key={d} tone="neutral">{d}</StatusPill>)}</span>
            ) : <span className={s.pairValue} data-muted>None</span>}
          </div>
        </div>
      </div>

      <div className={s.section}>
        <p className={s.sectionTitle}>Repayment &amp; affordability</p>
        <div className={s.pairs}>
          <Pair label="Maximum repayment period" value={`${v.max_repayment_period_months} months`} />
          <Pair label="Deduction ceiling" value={percent(v.max_deduction_pct_of_disposable_income, 0)} desc="Monthly deduction may not exceed this share of disposable income." />
        </div>
      </div>

      <div className={s.section}>
        <p className={s.sectionTitle}>Risk classification thresholds</p>
        <div className={s.riskScale}>
          <div className={s.riskBar} role="img" aria-label={`Low up to ${v.risk_thresholds.low}, Medium up to ${v.risk_thresholds.medium}, High up to ${v.risk_thresholds.high}, Very high above ${v.risk_thresholds.high}`}>
            <span className={s.riskSeg} style={{ flexGrow: v.risk_thresholds.low, background: "var(--positive-solid)" }} />
            <span className={s.riskSeg} style={{ flexGrow: v.risk_thresholds.medium - v.risk_thresholds.low, background: "var(--info-solid)" }} />
            <span className={s.riskSeg} style={{ flexGrow: v.risk_thresholds.high - v.risk_thresholds.medium, background: "var(--caution-solid)" }} />
            <span className={s.riskSeg} style={{ flexGrow: 100 - v.risk_thresholds.high, background: "var(--critical-solid)" }} />
          </div>
          <div className={s.riskLegend}>
            <span className={s.riskItem}><span className={s.riskDot} style={{ background: "var(--positive-solid)" }} />Low <strong>≤ {v.risk_thresholds.low}</strong></span>
            <span className={s.riskItem}><span className={s.riskDot} style={{ background: "var(--info-solid)" }} />Medium <strong>≤ {v.risk_thresholds.medium}</strong></span>
            <span className={s.riskItem}><span className={s.riskDot} style={{ background: "var(--caution-solid)" }} />High <strong>≤ {v.risk_thresholds.high}</strong></span>
            <span className={s.riskItem}><span className={s.riskDot} style={{ background: "var(--critical-solid)" }} />Very high <strong>&gt; {v.risk_thresholds.high}</strong></span>
          </div>
        </div>
      </div>

      <div className={s.section}>
        <p className={s.sectionTitle}>Approval</p>
        <div className={s.pairs}>
          <Pair label="Auto-approve at/below risk" value={v.auto_approve_below_risk !== null ? String(v.auto_approve_below_risk) : "Disabled"} muted={v.auto_approve_below_risk === null} desc="Low-risk requests at/below this score are approved automatically." />
          <Pair label="Second approver required above" value={v.requires_second_approver_above !== null ? cur(v.requires_second_approver_above) : "Not required"} muted={v.requires_second_approver_above === null} desc="Advances above this amount need a second approver." />
        </div>
      </div>

      <div className={s.provenance}>
        <span><GitCommitVertical aria-hidden width={13} height={13} /> Version {v.version}</span>
        <span><User aria-hidden width={13} height={13} /> {v.created_by}</span>
        <span><CalendarDays aria-hidden width={13} height={13} /> Effective {shortDate(v.effective_from)}</span>
      </div>
    </div>
  );
}

function PublishForm({
  baseVersion, nextVersion, createdBy, effectiveFrom, tenant, onPublish, onCancel,
}: {
  baseVersion: PolicyVersion; nextVersion: number; createdBy: string; effectiveFrom: string;
  tenant: { currency: string; locale: string };
  onPublish: (v: PolicyVersion) => void; onCancel: () => void;
}) {
  const [f, setF] = useState({
    max_advance_amount: baseVersion.max_advance_amount,
    max_advance_pct_of_salary: Math.round(baseVersion.max_advance_pct_of_salary * 100),
    min_tenure_months: baseVersion.min_tenure_months,
    max_concurrent_advances: baseVersion.max_concurrent_advances,
    max_repayment_period_months: baseVersion.max_repayment_period_months,
    max_deduction_pct: Math.round(baseVersion.max_deduction_pct_of_disposable_income * 100),
    risk_low: baseVersion.risk_thresholds.low,
    risk_medium: baseVersion.risk_thresholds.medium,
    risk_high: baseVersion.risk_thresholds.high,
    second_approver: baseVersion.requires_second_approver_above ?? 0,
    change_summary: "",
  });
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((p) => ({ ...p, [k]: v }));
  const valid = f.change_summary.trim().length >= 10 && f.max_advance_amount > 0 && f.risk_low < f.risk_medium && f.risk_medium < f.risk_high;

  const submit = () => {
    onPublish({
      version: nextVersion, is_active: true, effective_from: effectiveFrom, effective_to: null, created_by: createdBy,
      change_summary: f.change_summary.trim(),
      max_advance_amount: f.max_advance_amount, max_advance_pct_of_salary: f.max_advance_pct_of_salary / 100,
      min_tenure_months: f.min_tenure_months, max_concurrent_advances: f.max_concurrent_advances,
      department_restrictions: baseVersion.department_restrictions, role_restrictions: baseVersion.role_restrictions,
      max_repayment_period_months: f.max_repayment_period_months, max_deduction_pct_of_disposable_income: f.max_deduction_pct / 100,
      risk_thresholds: { low: f.risk_low, medium: f.risk_medium, high: f.risk_high },
      auto_approve_below_risk: baseVersion.auto_approve_below_risk,
      requires_second_approver_above: f.second_approver > 0 ? f.second_approver : null,
    });
  };

  return (
    <form className={s.form} onSubmit={(e) => { e.preventDefault(); if (valid) submit(); }}>
      <div className={s.immutableNote}>
        <ShieldCheck aria-hidden />
        <p>Version {nextVersion} will be recorded immutably and take effect on {shortDate(effectiveFrom)}. Version {baseVersion.version} is preserved as a superseded record — nothing is overwritten.</p>
      </div>

      <div className={s.formSection}>
        <p className={s.formSectionTitle}>Advance limits</p>
        <div className={s.formGrid}>
          <Field label="Maximum advance"><Money value={f.max_advance_amount} onChange={(n) => set("max_advance_amount", n)} /></Field>
          <Field label="Share of monthly net"><Pct value={f.max_advance_pct_of_salary} onChange={(n) => set("max_advance_pct_of_salary", n)} /></Field>
        </div>
      </div>
      <div className={s.formSection}>
        <p className={s.formSectionTitle}>Eligibility &amp; affordability</p>
        <div className={s.formGrid}>
          <Field label="Minimum tenure (months)"><Num value={f.min_tenure_months} onChange={(n) => set("min_tenure_months", n)} /></Field>
          <Field label="Concurrent advances"><Num value={f.max_concurrent_advances} onChange={(n) => set("max_concurrent_advances", n)} /></Field>
          <Field label="Max repayment period (months)"><Num value={f.max_repayment_period_months} onChange={(n) => set("max_repayment_period_months", n)} /></Field>
          <Field label="Deduction ceiling"><Pct value={f.max_deduction_pct} onChange={(n) => set("max_deduction_pct", n)} /></Field>
        </div>
      </div>
      <div className={s.formSection}>
        <p className={s.formSectionTitle}>Risk thresholds (score, 0–100)</p>
        <div className={s.formGrid}>
          <Field label="Low ≤"><Num value={f.risk_low} onChange={(n) => set("risk_low", n)} /></Field>
          <Field label="Medium ≤"><Num value={f.risk_medium} onChange={(n) => set("risk_medium", n)} /></Field>
          <Field label="High ≤"><Num value={f.risk_high} onChange={(n) => set("risk_high", n)} /></Field>
          <Field label="Second approver above"><Money value={f.second_approver} onChange={(n) => set("second_approver", n)} /></Field>
        </div>
        {!(f.risk_low < f.risk_medium && f.risk_medium < f.risk_high) && <span className={s.diffHint} style={{ color: "var(--critical-fg)" }}>Risk thresholds must increase from low to high.</span>}
      </div>
      <div className={s.formSection}>
        <p className={s.formSectionTitle}>Change note</p>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="pol-note">What changed and why? (required — recorded with the version)</label>
          <textarea id="pol-note" className={s.textarea} value={f.change_summary} onChange={(e) => set("change_summary", e.target.value)} placeholder="e.g. Raised the maximum advance to $9,000 following the Q3 affordability review." required />
        </div>
      </div>

      <div className={s.formButtons}>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={!valid}>Publish version {nextVersion}</Button>
      </div>
      <p className={s.previewNote}>Preview — publishes to this screen but isn’t persisted to the backend.</p>
    </form>
  );
}

/* Small form field helpers */
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className={s.field}><span className={s.fieldLabel}>{label}</span>{children}</div>;
}
function Num({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return <input className={s.input} type="number" min={0} value={value} onChange={(e) => onChange(Number(e.target.value))} />;
}
function Money({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return <span className={s.inputWrap}><span className={s.prefix}>$</span><input className={`${s.input} ${s.hasPrefix}`} type="number" min={0} step={100} value={value} onChange={(e) => onChange(Number(e.target.value))} /></span>;
}
function Pct({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return <span className={s.inputWrap}><input className={`${s.input} ${s.hasSuffix}`} type="number" min={0} max={100} value={value} onChange={(e) => onChange(Number(e.target.value))} /><span className={s.suffix}>%</span></span>;
}
