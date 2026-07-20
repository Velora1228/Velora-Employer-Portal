"use client";

import { useMemo, useState } from "react";
import type { LucideIcon } from "lucide-react";
import {
  ChevronRight, ScrollText, ClipboardCheck, Landmark, Banknote, HandCoins, FileX2,
  PencilLine, Upload, ShieldCheck, Eye, Lock, History, ServerCrash, RotateCw,
} from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { getAuditData } from "@/lib/fixtures";
import type { AuditEntry } from "@/lib/types";
import { can } from "@/lib/permissions";
import { relativeTime, shortDate, type StatusTone } from "@/lib/format";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import s from "./audit.module.css";

type Category = "decisions" | "servicing" | "policy" | "roster" | "access";
const ACTION_META: Record<string, { cat: Category; icon: LucideIcon; tone: StatusTone }> = {
  policy_publish: { cat: "policy", icon: ScrollText, tone: "info" },
  decision: { cat: "decisions", icon: ClipboardCheck, tone: "info" },
  advance_disbursed: { cat: "servicing", icon: Landmark, tone: "neutral" },
  settlement: { cat: "servicing", icon: Banknote, tone: "positive" },
  waiver: { cat: "servicing", icon: HandCoins, tone: "info" },
  write_off: { cat: "servicing", icon: FileX2, tone: "critical" },
  employee_update: { cat: "roster", icon: PencilLine, tone: "neutral" },
  employee_import: { cat: "roster", icon: Upload, tone: "neutral" },
  consent_update: { cat: "roster", icon: ShieldCheck, tone: "neutral" },
  sensitive_read: { cat: "access", icon: Eye, tone: "caution" },
};
const FILTERS: { id: "all" | Category; label: string }[] = [
  { id: "all", label: "All" }, { id: "decisions", label: "Decisions" }, { id: "servicing", label: "Servicing" },
  { id: "policy", label: "Policy" }, { id: "roster", label: "Roster" }, { id: "access", label: "Sensitive reads" },
];

export function AuditView() {
  const { scenario, stale, uiState, viewer, tenant, now, reload } = usePortal();
  const data = useMemo(() => getAuditData(scenario, stale), [scenario, stale]);
  const [filter, setFilter] = useState<"all" | Category>("all");
  const [open, setOpen] = useState<Set<string>>(new Set());

  if (!can(viewer, "audit:read")) {
    return (
      <div className={s.surfaceState}>
        <EmptyState icon={Lock} title="Audit log is restricted"
          description="The immutable audit trail is available to Company Admin and Compliance Officer roles. Your role doesn’t have access to this section." />
      </div>
    );
  }
  if (uiState === "error") {
    return (
      <div className={s.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}><ServerCrash aria-hidden strokeWidth={2} /></span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load the audit log</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }

  const counts: Record<string, number> = { all: data.entries.length };
  for (const f of FILTERS) if (f.id !== "all") counts[f.id] = data.entries.filter((e) => ACTION_META[e.action_type]?.cat === f.id).length;
  const filtered = filter === "all" ? data.entries : data.entries.filter((e) => ACTION_META[e.action_type]?.cat === filter);

  const toggle = (id: string) => setOpen((prev) => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n; });

  return (
    <div className={s.page}>
      <div className={s.headRow}>
        <div className={s.intro}>
          <h2 className={s.introTitle}>Audit log</h2>
          <p className={s.introSub}>Every change to {tenant.name}’s program — and every sensitive read — recorded immutably with before/after state. Nothing here can be edited or deleted.</p>
        </div>
        <span className={s.immutableTag}><Lock aria-hidden /> Append-only · immutable</span>
      </div>

      <div className={s.filterBar} role="group" aria-label="Filter audit entries">
        {FILTERS.map((f) => (
          <button key={f.id} className={s.chip} aria-pressed={filter === f.id} onClick={() => setFilter(f.id)}>
            {f.label}<span className={s.chipCount} data-numeric>{counts[f.id] ?? 0}</span>
          </button>
        ))}
      </div>

      <div className={s.log}>
        {filtered.length === 0 ? (
          <div style={{ padding: "var(--space-2xl)" }}><EmptyState icon={History} title="No entries" description="No audit entries match this filter." /></div>
        ) : filtered.map((e) => (
          <AuditRow key={e.id} entry={e} expanded={open.has(e.id)} onToggle={() => toggle(e.id)} now={now} tenantLocale={tenant.locale} />
        ))}
      </div>
    </div>
  );
}

function AuditRow({ entry: e, expanded, onToggle, now, tenantLocale }: {
  entry: AuditEntry; expanded: boolean; onToggle: () => void; now: Date; tenantLocale: string;
}) {
  const meta = ACTION_META[e.action_type] ?? { icon: History, tone: "neutral" as StatusTone };
  const Icon = meta.icon;
  const isAccess = e.kind === "access";

  return (
    <div className={s.entry}>
      <button className={s.entryHead} aria-expanded={expanded} onClick={onToggle}>
        <span className={s.entryIcon} data-tone={meta.tone} aria-hidden><Icon strokeWidth={2} /></span>
        <span className={s.entryMain}>
          <span className={s.entryTop}>
            <span className={s.entryAction}>{e.action_label}</span>
            <span className={s.entryActor}>by {e.actor}</span>
          </span>
          <span className={s.entryTarget}>{e.entity_type} · <code>{e.entity_id}</code></span>
        </span>
        <span className={s.entryMeta}>
          <span className={s.entryTime} title={shortDate(e.at, tenantLocale)}>{relativeTime(e.at, now, tenantLocale)}</span>
        </span>
        <ChevronRight className={s.chevron} aria-hidden />
      </button>

      {expanded && (
        <div className={s.diff}>
          {isAccess ? (
            <div className={s.accessBox}>
              <Eye aria-hidden />
              <p className={s.accessText}>Sensitive read under access context <strong>{e.access_context}</strong>. Only the access itself is logged — no protected attribute values were written to this record.</p>
            </div>
          ) : (
            <Diff before={e.before} after={e.after} />
          )}
          <p className={s.context}>Recorded {shortDate(e.at, tenantLocale)} · <strong>{e.request_context}</strong> · entry {e.id}</p>
        </div>
      )}
    </div>
  );
}

function Diff({ before, after }: { before: AuditEntry["before"]; after: AuditEntry["after"] }) {
  const keys = Array.from(new Set([...Object.keys(before ?? {}), ...Object.keys(after ?? {})]));
  return (
    <div className={s.diffGrid}>
      <span className={s.diffHeadCell}>Before</span>
      <span />
      <span className={s.diffHeadCell}>After</span>
      {keys.map((k) => {
        const b = before?.[k];
        const a = after?.[k];
        const changed = String(b ?? "—") !== String(a ?? "—");
        return (
          <FragmentRow key={k} k={k} before={b} after={a} changed={changed} />
        );
      })}
    </div>
  );
}

function FragmentRow({ k, before, after, changed }: { k: string; before: unknown; after: unknown; changed: boolean }) {
  return (
    <>
      <span className={s.diffKey}>{k.replace(/_/g, " ")}</span>
      <span className={s.diffBefore}>{before === undefined ? "—" : String(before)}</span>
      <span className={s.diffArrow} aria-hidden>→</span>
      <span className={s.diffAfter} data-changed={changed}>{after === undefined ? "—" : String(after)}</span>
    </>
  );
}
