"use client";

import { useEffect, useMemo, useState } from "react";
import { Landmark, ServerCrash, RotateCw } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { getAdvancesData } from "@/lib/fixtures";
import type { AdvanceServicing, DelinquencyState } from "@/lib/types";
import { can } from "@/lib/permissions";
import { currency, DELINQUENCY_META } from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { AdvanceDetail } from "./AdvanceDetail";
import s from "./advances.module.css";

type FilterId = "all" | "current" | "delinquent" | "settled" | "written_off";
const DELINQ: DelinquencyState[] = ["dpd_1_29", "dpd_30_59", "dpd_60_89", "dpd_90_plus"];

const FILTERS: { id: FilterId; label: string; match: (st: DelinquencyState) => boolean }[] = [
  { id: "all", label: "All", match: () => true },
  { id: "current", label: "Current", match: (st) => st === "current" },
  { id: "delinquent", label: "Delinquent", match: (st) => DELINQ.includes(st) },
  { id: "settled", label: "Settled", match: (st) => st === "settled" },
  { id: "written_off", label: "Written off", match: (st) => st === "written_off" },
];

export function AdvancesView() {
  const { scenario, stale, uiState, tenant, viewer, now, reload } = usePortal();
  const base = useMemo(() => getAdvancesData(scenario, stale), [scenario, stale]);
  const canRecord = can(viewer, "repayment:record");
  const canAdjust = can(viewer, "repayment:adjust");

  const [overrides, setOverrides] = useState<Record<string, AdvanceServicing>>({});
  const [filter, setFilter] = useState<FilterId>("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<"list" | "detail">("list");

  useEffect(() => { setOverrides({}); }, [scenario, stale]);

  const advances = useMemo(
    () => base.advances.map((a) => overrides[a.recommendation_id] ?? a),
    [base.advances, overrides],
  );

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const f of FILTERS) c[f.id] = advances.filter((a) => f.match(a.delinquency_state)).length;
    return c;
  }, [advances]);

  const activeFilter = FILTERS.find((f) => f.id === filter)!;
  const filtered = advances.filter((a) => activeFilter.match(a.delinquency_state));

  useEffect(() => {
    if (filtered.length === 0) { setSelectedId(null); return; }
    if (!selectedId || !filtered.some((a) => a.recommendation_id === selectedId)) setSelectedId(filtered[0].recommendation_id);
  }, [filter, advances]); // eslint-disable-line react-hooks/exhaustive-deps

  const selected = advances.find((a) => a.recommendation_id === selectedId) ?? null;
  const onApply = (a: AdvanceServicing) => setOverrides((o) => ({ ...o, [a.recommendation_id]: a }));
  const selectRow = (id: string) => { setSelectedId(id); setView("detail"); };

  if (uiState === "error") {
    return (
      <div className={s.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}><ServerCrash aria-hidden strokeWidth={2} /></span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load advances</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }

  if (uiState === "loading") {
    return (
      <div className={s.page}>
        <div className={s.intro}><Skeleton width="10rem" height="1.3rem" /><Skeleton width="26rem" height="0.9rem" /></div>
        <Skeleton height="2.25rem" radius="var(--radius-pill)" width="60%" />
        <div className={s.layout}>
          <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-md)", display: "flex", flexDirection: "column", gap: "var(--space-md)" }}>
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} height="3.5rem" />)}
          </div>
          <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-lg)", display: "flex", flexDirection: "column", gap: "var(--space-md)" }}>
            <Skeleton width="40%" height="1.2rem" /><Skeleton height="4rem" /><Skeleton height="10rem" />
          </div>
        </div>
      </div>
    );
  }

  if (advances.length === 0) {
    return (
      <div className={s.page}>
        <Intro tenant={tenant.name} />
        <div className={s.surfaceState}>
          <EmptyState icon={Landmark} title="No funded advances yet" description="Once requests are approved and disbursed, each advance appears here with its repayment schedule and cash ledger." />
        </div>
      </div>
    );
  }

  return (
    <div className={s.page}>
      <Intro tenant={tenant.name} />
      <div className={s.filterBar} role="group" aria-label="Filter advances by state">
        {FILTERS.map((f) => (
          <button key={f.id} className={s.chip} aria-pressed={filter === f.id}
            onClick={() => { setFilter(f.id); const first = advances.find((a) => f.match(a.delinquency_state)); setSelectedId(first ? first.recommendation_id : null); }}>
            {f.label}<span className={s.chipCount} data-numeric>{counts[f.id]}</span>
          </button>
        ))}
      </div>

      <div className={s.layout} data-view={view}>
        <div className={s.listPane}>
          <div className={s.list} role="listbox" aria-label="Funded advances">
            {filtered.length === 0 ? (
              <p className={s.listEmpty}>No advances match this filter.</p>
            ) : filtered.map((a) => {
              const st = DELINQUENCY_META[a.delinquency_state];
              const progress = a.principal > 0 ? a.amount_repaid / a.principal : 0;
              return (
                <button key={a.recommendation_id} className={s.aRow} role="option" aria-selected={a.recommendation_id === selectedId}
                  aria-current={a.recommendation_id === selectedId} onClick={() => selectRow(a.recommendation_id)}>
                  <span className={s.aTop}>
                    <span className={s.aName}>{a.employee_name}</span>
                    <StatusPill tone={st.tone} dot>{st.short}</StatusPill>
                  </span>
                  <span className={s.aSub}>{a.employee_external_id} · {a.department} · {a.purpose}</span>
                  <span className={s.aProg}>
                    <span className={s.aBar}><span className={s.aBarFill} data-tone={st.tone} style={{ width: `${Math.round(progress * 100)}%` }} /></span>
                    <span className={s.aOut} data-numeric>{a.outstanding > 0 ? `${currency(a.outstanding)} left` : "Cleared"}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <div className={s.detailPane}>
          {selected ? (
            <AdvanceDetail advance={selected} now={now} canRecord={canRecord} canAdjust={canAdjust}
              viewerName={viewer.name} onApply={onApply} onBack={() => setView("list")} />
          ) : (
            <div className={s.detail}><div className={s.detailEmpty}><EmptyState icon={Landmark} title="Select an advance" description="Choose a funded advance to see its schedule, ledger and delinquency, and to service it." /></div></div>
          )}
        </div>
      </div>
    </div>
  );
}

function Intro({ tenant }: { tenant: string }) {
  return (
    <div className={s.intro}>
      <h2 className={s.introTitle}>Advances</h2>
      <p className={s.introSub}>Service {tenant}’s funded advances — track repayment against schedule, review the append-only cash ledger, and record payments, waivers or write-offs.</p>
    </div>
  );
}
