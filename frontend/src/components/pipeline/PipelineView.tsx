"use client";

import { useEffect, useMemo, useState } from "react";
import { Inbox, ServerCrash, RotateCw } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { getPipelineData } from "@/lib/fixtures";
import type { HumanDecision, PipelineRequest, RequestStatus } from "@/lib/types";
import { can } from "@/lib/permissions";
import { currency, relativeTime, REQUEST_STATUS_META } from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { RequestDetail } from "./RequestDetail";
import s from "./pipeline.module.css";

type FilterId = "needs_review" | "all" | "pending" | "approved" | "rejected" | "not_eligible" | "withdrawn";

const FILTERS: { id: FilterId; label: string; match: (st: RequestStatus) => boolean }[] = [
  { id: "needs_review", label: "Needs review", match: (st) => st === "ready_for_review" },
  { id: "all", label: "All", match: () => true },
  { id: "pending", label: "Pending", match: (st) => st === "pending_assessment" },
  { id: "approved", label: "Approved", match: (st) => st === "approved" || st === "modified_approved" },
  { id: "rejected", label: "Rejected", match: (st) => st === "rejected" },
  { id: "not_eligible", label: "Not eligible", match: (st) => st === "not_eligible" },
  { id: "withdrawn", label: "Withdrawn", match: (st) => st === "withdrawn" },
];

function statusFromAction(a: HumanDecision["action"]): RequestStatus {
  return a === "approved" ? "approved" : a === "modified" ? "modified_approved" : "rejected";
}

export function PipelineView() {
  const { scenario, stale, uiState, tenant, viewer, now, reload } = usePortal();
  const base = useMemo(() => getPipelineData(scenario, stale), [scenario, stale]);
  const canDecide = can(viewer, "request:decide");

  const [overrides, setOverrides] = useState<Record<string, HumanDecision>>({});
  const [filter, setFilter] = useState<FilterId>("needs_review");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<"list" | "detail">("list");

  // reset when the underlying data changes (scenario / role switch)
  useEffect(() => { setOverrides({}); }, [scenario, stale]);

  const requests: PipelineRequest[] = useMemo(
    () => base.requests.map((r) =>
      overrides[r.request_id]
        ? { ...r, decision: overrides[r.request_id], status: statusFromAction(overrides[r.request_id].action) }
        : r),
    [base.requests, overrides],
  );

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const f of FILTERS) c[f.id] = requests.filter((r) => f.match(r.status)).length;
    return c;
  }, [requests]);

  const activeFilter = FILTERS.find((f) => f.id === filter)!;
  const filtered = requests.filter((r) => activeFilter.match(r.status));

  // keep a valid selection within the filtered list
  useEffect(() => {
    if (filtered.length === 0) { setSelectedId(null); return; }
    if (!selectedId || !filtered.some((r) => r.request_id === selectedId)) {
      setSelectedId(filtered[0].request_id);
    }
  }, [filter, requests]); // eslint-disable-line react-hooks/exhaustive-deps

  const selected = requests.find((r) => r.request_id === selectedId) ?? null;

  const onDecide = (id: string, d: HumanDecision) => setOverrides((o) => ({ ...o, [id]: d }));
  const selectRow = (id: string) => { setSelectedId(id); setView("detail"); };

  if (uiState === "error") {
    return (
      <div className={s.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}><ServerCrash aria-hidden strokeWidth={2} /></span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load the pipeline</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }

  if (uiState === "loading") {
    return (
      <div className={s.page}>
        <div className={s.intro}><Skeleton width="12rem" height="1.3rem" /><Skeleton width="26rem" height="0.9rem" /></div>
        <Skeleton height="2.25rem" radius="var(--radius-pill)" width="70%" />
        <div className={s.layout}>
          <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-md)", display: "flex", flexDirection: "column", gap: "var(--space-md)" }}>
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} height="3rem" />)}
          </div>
          <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-lg)", display: "flex", flexDirection: "column", gap: "var(--space-md)" }}>
            <Skeleton width="40%" height="1.2rem" /><Skeleton height="5rem" /><Skeleton height="8rem" />
          </div>
        </div>
      </div>
    );
  }

  if (requests.length === 0) {
    return (
      <div className={s.page}>
        <Intro tenant={tenant.name} />
        <div className={s.surfaceState}>
          <EmptyState icon={Inbox} title="No advance requests yet" description="When employees request an advance, each one appears here with the recommendation engine’s assessment, ready for review." />
        </div>
      </div>
    );
  }

  return (
    <div className={s.page}>
      <Intro tenant={tenant.name} />

      <div className={s.filterBar} role="group" aria-label="Filter requests by status">
        {FILTERS.map((f) => (
          <button key={f.id} className={s.chip} aria-pressed={filter === f.id}
            onClick={() => { setFilter(f.id); const first = requests.find((r) => f.match(r.status)); setSelectedId(first ? first.request_id : null); }}>
            {f.label}
            <span className={s.chipCount} data-numeric>{counts[f.id]}</span>
          </button>
        ))}
      </div>

      <div className={s.layout} data-view={view}>
        <div className={s.listPane}>
          <div className={s.list} role="listbox" aria-label="Advance requests">
            {filtered.length === 0 ? (
              <p className={s.listEmpty}>No requests match this filter.</p>
            ) : filtered.map((r) => {
              const st = REQUEST_STATUS_META[r.status];
              const amt = r.recommendation.recommended_amount || r.recommendation.requested_amount;
              return (
                <button key={r.request_id} className={s.qRow} role="option" aria-selected={r.request_id === selectedId}
                  aria-current={r.request_id === selectedId} onClick={() => selectRow(r.request_id)}>
                  <span className={s.qTop}>
                    <span className={s.qName}>{r.employee_name}</span>
                    <span className={s.qTime}>{relativeTime(r.submitted_at, now)}</span>
                  </span>
                  <span className={s.qSub}>{r.employee_external_id} · {r.department} · {r.purpose}</span>
                  <span className={s.qBottom}>
                    <StatusPill tone={st.tone} dot>{st.label}</StatusPill>
                    <span style={{ flex: 1 }} />
                    <span className={s.qAmount} data-numeric>{currency(amt, tenant.currency, tenant.locale)}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <div className={s.detailPane}>
          {selected ? (
            <RequestDetail request={selected} tenant={tenant} now={now} canDecide={canDecide}
              viewerName={viewer.name} onDecide={onDecide} onBack={() => setView("list")} />
          ) : (
            <div className={s.detail}><div className={s.detailEmpty}><EmptyState icon={Inbox} title="Select a request" description="Choose a request from the queue to see its recommendation and make a decision." /></div></div>
          )}
        </div>
      </div>
    </div>
  );
}

function Intro({ tenant }: { tenant: string }) {
  return (
    <div className={s.intro}>
      <h2 className={s.introTitle}>Advance pipeline</h2>
      <p className={s.introSub}>Review incoming advance requests for {tenant} — each carries the recommendation engine’s assessment. Decisions are recorded with a reason for the audit trail.</p>
    </div>
  );
}
