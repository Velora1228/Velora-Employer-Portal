"use client";

import { useEffect, useMemo, useState } from "react";
import { Search, Users, ServerCrash, RotateCw, ChevronDown } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import type { EmployeeStatus } from "@/lib/types";
import { EMPLOYMENT_TYPE_LABEL } from "@/lib/format";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { EmployeeProfileView } from "./EmployeeProfile";
import { useEmployees, useEmployeeProfile, type RosterFilters } from "./api";
import type { RosterEmployee } from "./viewmodel";
import s from "./roster.module.css";

const STATUS_TONE_DOT: Record<EmployeeStatus, string> = {
  active: "var(--positive-solid)", inactive: "var(--neutral-solid)", archived: "var(--faint)",
};

function rowSub(e: RosterEmployee): string {
  // external_id is already the row title; the subline carries role/department.
  return [e.job_role, e.department].filter(Boolean).join(" · ") || "—";
}

function idGlyph(externalId: string): string {
  return externalId.replace(/[^a-zA-Z0-9]/g, "").slice(0, 2).toUpperCase() || "—";
}

export function RosterView() {
  const { tenant, now } = usePortal();

  // Filter state. `query` is the raw input; `debouncedQuery` feeds the server so
  // we don't refetch on every keystroke.
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [status, setStatus] = useState<"all" | EmployeeStatus>("all");
  const [dept, setDept] = useState("all");
  const [type, setType] = useState<RosterFilters["employmentType"]>("all");

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<"list" | "detail">("list");

  useEffect(() => {
    const t = setTimeout(() => setDebouncedQuery(query), 300);
    return () => clearTimeout(t);
  }, [query]);

  const filters: RosterFilters = useMemo(
    () => ({ q: debouncedQuery, status, employmentType: type, department: dept }),
    [debouncedQuery, status, type, dept],
  );

  const list = useEmployees(filters);
  const employees = list.data?.employees ?? [];

  // Department options are derived from the loaded dataset (F1 decision 2); a
  // dedicated distinct-departments endpoint can replace this later if needed.
  const departments = useMemo(
    () => Array.from(new Set(employees.map((e) => e.department).filter(Boolean) as string[])).sort(),
    [employees],
  );

  const hasActiveFilters =
    debouncedQuery.trim() !== "" || status !== "all" || dept !== "all" || type !== "all";

  const profile = useEmployeeProfile(selectedId, now);

  const selectRow = (id: string) => { setSelectedId(id); setView("detail"); };

  /* ---- Whole-surface error / loading (initial list load) ---------------- */
  if (list.isError) {
    return (
      <div className={s.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}><ServerCrash aria-hidden strokeWidth={2} /></span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load the roster</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={() => list.refetch()} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }

  if (list.isPending) {
    return (
      <div className={s.page}>
        <div className={s.intro}><Skeleton width="8rem" height="1.3rem" /><Skeleton width="26rem" height="0.9rem" /></div>
        <Skeleton height="2.5rem" radius="var(--radius-md)" />
        <div className={s.layout}>
          <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-md)", display: "flex", flexDirection: "column", gap: "var(--space-md)" }}>
            {[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} height="3rem" />)}
          </div>
          <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", padding: "var(--space-lg)", display: "flex", flexDirection: "column", gap: "var(--space-md)" }}>
            <Skeleton width="40%" height="1.4rem" /><Skeleton height="6rem" /><Skeleton height="8rem" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Roster</h2>
        <p className={s.introSub}>{tenant.name}’s workforce — the employment data that keeps advance recommendations sound. Search, review a profile, and keep records current.</p>
      </div>

      <div className={s.toolbar}>
        <span className={s.searchWrap}>
          <Search aria-hidden />
          <input className={s.search} placeholder="Search by ID, role or department…" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search roster" />
        </span>
      </div>

      <div className={s.filters}>
        <div className={s.filterField}>
          <label className={s.filterLabel} htmlFor="f-status">Status</label>
          <select id="f-status" className={s.select} value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>
            <option value="all">All</option><option value="active">Active</option><option value="inactive">Inactive</option><option value="archived">Archived</option>
          </select>
        </div>
        <div className={s.filterField}>
          <label className={s.filterLabel} htmlFor="f-dept">Department</label>
          <select id="f-dept" className={s.select} value={dept} onChange={(e) => setDept(e.target.value)}>
            <option value="all">All</option>{departments.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>
        <div className={s.filterField}>
          <label className={s.filterLabel} htmlFor="f-type">Type</label>
          <select id="f-type" className={s.select} value={type} onChange={(e) => setType(e.target.value as typeof type)}>
            <option value="all">All</option><option value="full_time">Full-time</option><option value="contract">Contract</option><option value="part_time">Part-time</option>
          </select>
        </div>
        <span className={s.resultCount}>
          {employees.length} loaded{list.hasNextPage ? "+" : ""}
          {list.isFetching && !list.isFetchingNextPage ? " · updating…" : ""}
        </span>
      </div>

      <div className={s.layout} data-view={view}>
        <div className={s.listPane}>
          <div className={s.list} role="listbox" aria-label="Employees">
            {employees.length === 0 ? (
              hasActiveFilters ? (
                <p className={s.listEmpty}>No employees match your search or filters.</p>
              ) : (
                <div style={{ padding: "var(--space-lg)" }}>
                  <EmptyState icon={Users} title="No employees yet" description="This company has no employee records. Once employees are added, they’ll appear here." />
                </div>
              )
            ) : employees.map((e) => (
              <button key={e.id} className={s.eRow} role="option" aria-selected={e.id === selectedId}
                aria-current={e.id === selectedId} onClick={() => selectRow(e.id)}>
                <span className={s.avatar} aria-hidden>{idGlyph(e.external_id)}</span>
                <span className={s.eMain}>
                  <span className={s.eTop}>
                    <span className={s.eName}>{e.external_id}</span>
                    <span className={s.eDot} style={{ background: STATUS_TONE_DOT[e.status] }} aria-hidden />
                  </span>
                  <span className={s.eSub}>{rowSub(e)}</span>
                  <span className={s.eSub}>{EMPLOYMENT_TYPE_LABEL[e.employment_type]}</span>
                </span>
              </button>
            ))}
            {employees.length > 0 && list.hasNextPage && (
              // Inside the scroll container (not a sibling below it): the list is
              // position:sticky, so a trailing sibling gets overlapped after scroll.
              <div style={{ padding: "var(--space-md)", display: "flex", justifyContent: "center" }}>
                <Button variant="secondary" icon={ChevronDown} onClick={() => list.fetchNextPage()} disabled={list.isFetchingNextPage}>
                  {list.isFetchingNextPage ? "Loading…" : "Load more"}
                </Button>
              </div>
            )}
          </div>
        </div>

        <div className={s.detailPane}>
          {selectedId === null ? (
            <div className={s.detail}><div className={s.detailEmpty}><EmptyState icon={Users} title="Select an employee" description="Choose someone from the roster to see their employment data, obligations, consents and history." /></div></div>
          ) : profile.isPending ? (
            <div className={s.detail} style={{ display: "flex", flexDirection: "column", gap: "var(--space-md)" }}>
              <Skeleton width="40%" height="1.6rem" /><Skeleton height="5rem" /><Skeleton height="7rem" /><Skeleton height="6rem" />
            </div>
          ) : profile.isError ? (
            <div className={s.detail}>
              <div className={s.detailEmpty}>
                <EmptyState icon={ServerCrash} title="Couldn’t load this profile" description="The request failed. Your data is safe — this is a display error." />
                <div style={{ display: "flex", justifyContent: "center", marginTop: "var(--space-sm)" }}>
                  <Button variant="secondary" icon={RotateCw} onClick={() => profile.refetch()}>Try again</Button>
                </div>
              </div>
            </div>
          ) : profile.data ? (
            <EmployeeProfileView profile={profile.data} onBack={() => setView("list")} />
          ) : null}
        </div>
      </div>
    </div>
  );
}
