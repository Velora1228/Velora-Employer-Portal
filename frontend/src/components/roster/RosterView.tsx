"use client";

import { useEffect, useMemo, useState } from "react";
import { Search, UserPlus, Upload, Users, ServerCrash, RotateCw } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { getRosterData } from "@/lib/fixtures";
import type { EmployeeProfile, EmployeeStatus, ImportReport } from "@/lib/types";
import { can } from "@/lib/permissions";
import { EMPLOYEE_STATUS_META, EMPLOYMENT_TYPE_LABEL } from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/ui/EmptyState";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { Modal } from "@/components/ui/Modal";
import { EmployeeProfileView } from "./EmployeeProfile";
import { EmployeeForm, type EmployeeFormValues } from "./EmployeeForm";
import { ImportDialog } from "./ImportDialog";
import s from "./roster.module.css";

const STATUS_TONE_DOT: Record<EmployeeStatus, string> = {
  active: "var(--positive-solid)", inactive: "var(--neutral-solid)", archived: "var(--faint)",
};

export function RosterView() {
  const { scenario, stale, uiState, viewer, tenant, now, reload } = usePortal();
  const base = useMemo(() => getRosterData(scenario, stale), [scenario, stale]);
  const canWrite = can(viewer, "employee:write");
  const canManage = can(viewer, "employee:manage");
  const canImport = can(viewer, "employee:import");

  const [added, setAdded] = useState<EmployeeProfile[]>([]);
  const [patches, setPatches] = useState<Record<string, Partial<EmployeeProfile>>>({});
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<"all" | EmployeeStatus>("all");
  const [dept, setDept] = useState("all");
  const [type, setType] = useState("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<"list" | "detail">("list");
  const [modal, setModal] = useState<"none" | "add" | "edit" | "import">("none");
  const [editing, setEditing] = useState<EmployeeProfile | null>(null);

  useEffect(() => { setAdded([]); setPatches({}); }, [scenario, stale]);

  const employees = useMemo<EmployeeProfile[]>(
    () => [...added, ...base.employees].map((e) => patches[e.employee_id] ? { ...e, ...patches[e.employee_id] } : e),
    [added, base.employees, patches],
  );

  const departments = useMemo(() => Array.from(new Set(employees.map((e) => e.department))).sort(), [employees]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return employees.filter((e) => {
      if (status !== "all" && e.status !== status) return false;
      if (dept !== "all" && e.department !== dept) return false;
      if (type !== "all" && e.employment_type !== type) return false;
      if (q && !`${e.name} ${e.external_id} ${e.job_role} ${e.department}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [employees, query, status, dept, type]);

  useEffect(() => {
    if (filtered.length === 0) { setSelectedId(null); return; }
    if (!selectedId || !filtered.some((e) => e.employee_id === selectedId)) setSelectedId(filtered[0].employee_id);
  }, [query, status, dept, type, employees]); // eslint-disable-line react-hooks/exhaustive-deps

  const selected = employees.find((e) => e.employee_id === selectedId) ?? null;
  const selectRow = (id: string) => { setSelectedId(id); setView("detail"); };

  const addEmployee = (v: EmployeeFormValues) => {
    const id = `emp_new_${added.length + 1}`;
    const profile: EmployeeProfile = {
      employee_id: id, external_id: v.external_id, name: v.name, job_role: v.job_role, department: v.department,
      work_location: v.work_location, employment_type: v.employment_type, status: "active", date_of_joining: v.date_of_joining,
      gross_salary: v.gross_salary, net_salary: v.net_salary, fixed_variable_split: { fixed: 100, variable: 0 },
      contract_end_date: null, probation_status: "on_probation", notice_flag: false, resignation_date: null, active_advances: 0,
      obligations: [], consents: [{ consent_type: "banking_data", status: "granted", granted_at: now.toISOString().slice(0, 10), expires_at: null }],
      history: [{ event_id: `${id}-h0`, event_type: "joined", event_date: v.date_of_joining, detail: "Added to the roster" }],
    };
    setAdded((a) => [profile, ...a]); setSelectedId(id); setView("detail"); setModal("none");
  };

  const editEmployee = (v: EmployeeFormValues) => {
    if (!editing) return;
    setPatches((p) => ({ ...p, [editing.employee_id]: { ...p[editing.employee_id], name: v.name, job_role: v.job_role, department: v.department, work_location: v.work_location, employment_type: v.employment_type, gross_salary: v.gross_salary, net_salary: v.net_salary } }));
    setModal("none"); setEditing(null);
  };

  const onLifecycle = (id: string, st: EmployeeStatus) => setPatches((p) => ({ ...p, [id]: { ...p[id], status: st } }));

  const applyImport = (report: ImportReport) => {
    const existing = new Set(employees.map((e) => e.external_id));
    const created: EmployeeProfile[] = report.rows.filter((r) => r.outcome === "created" && !existing.has(r.external_id)).map((r, i) => ({
      employee_id: `emp_imp_${i}`, external_id: r.external_id, name: r.name, job_role: "New hire", department: "Operations",
      work_location: "—", employment_type: "full_time", status: "active", date_of_joining: now.toISOString().slice(0, 10),
      gross_salary: 0, net_salary: 0, fixed_variable_split: { fixed: 100, variable: 0 }, contract_end_date: null,
      probation_status: "on_probation", notice_flag: false, resignation_date: null, active_advances: 0,
      obligations: [], consents: [], history: [{ event_id: `${r.external_id}-h0`, event_type: "joined", event_date: now.toISOString().slice(0, 10), detail: "Created via roster import" }],
    }));
    if (created.length) setAdded((a) => [...created, ...a]);
  };

  if (uiState === "error") {
    return (
      <div className={s.surfaceState}>
        <div style={{ maxWidth: "30rem", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: "var(--space-sm)" }}>
          <span style={{ display: "grid", placeItems: "center", width: "3rem", height: "3rem", borderRadius: "var(--radius-lg)", background: "var(--critical-bg)", color: "var(--critical-fg)" }}><ServerCrash aria-hidden strokeWidth={2} /></span>
          <p style={{ fontSize: "var(--text-lg)", fontWeight: 600, color: "var(--ink)" }}>Couldn’t load the roster</p>
          <p style={{ fontSize: "var(--text-sm)", color: "var(--muted)" }}>The request failed. Your data is safe — this is a display error.</p>
          <Button variant="primary" icon={RotateCw} onClick={reload} style={{ marginTop: "var(--space-xs)" }}>Try again</Button>
        </div>
      </div>
    );
  }

  if (uiState === "loading") {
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
          <input className={s.search} placeholder="Search by name, ID, role or department…" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search roster" />
        </span>
        <div className={s.actions}>
          {canImport && <Button variant="secondary" icon={Upload} onClick={() => setModal("import")}>Import CSV</Button>}
          {canWrite && <Button variant="primary" icon={UserPlus} onClick={() => setModal("add")}>Add employee</Button>}
        </div>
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
          <select id="f-type" className={s.select} value={type} onChange={(e) => setType(e.target.value)}>
            <option value="all">All</option><option value="full_time">Full-time</option><option value="contract">Contract</option><option value="part_time">Part-time</option>
          </select>
        </div>
        <span className={s.resultCount}>{filtered.length} of {employees.length}</span>
      </div>

      <div className={s.layout} data-view={view}>
        <div className={s.listPane}>
          <div className={s.list} role="listbox" aria-label="Employees">
            {filtered.length === 0 ? (
              <p className={s.listEmpty}>No employees match your search or filters.</p>
            ) : filtered.map((e) => (
              <button key={e.employee_id} className={s.eRow} role="option" aria-selected={e.employee_id === selectedId}
                aria-current={e.employee_id === selectedId} onClick={() => selectRow(e.employee_id)}>
                <span className={s.avatar} aria-hidden>{e.name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("")}</span>
                <span className={s.eMain}>
                  <span className={s.eTop}>
                    <span className={s.eName}>{e.name}</span>
                    <span className={s.eDot} style={{ background: STATUS_TONE_DOT[e.status] }} title={EMPLOYEE_STATUS_META[e.status].label} aria-hidden />
                  </span>
                  <span className={s.eSub}>{e.external_id} · {e.job_role} · {e.department}</span>
                  <span className={s.eSub}>{EMPLOYMENT_TYPE_LABEL[e.employment_type]}{e.active_advances > 0 ? ` · ${e.active_advances} advance${e.active_advances > 1 ? "s" : ""}` : ""}</span>
                </span>
              </button>
            ))}
          </div>
        </div>

        <div className={s.detailPane}>
          {selected ? (
            <EmployeeProfileView profile={selected} canWrite={canWrite} canManage={canManage}
              onEdit={(p) => { setEditing(p); setModal("edit"); }} onLifecycle={onLifecycle} onBack={() => setView("list")} />
          ) : (
            <div className={s.detail}><div className={s.detailEmpty}><EmptyState icon={Users} title="Select an employee" description="Choose someone from the roster to see their employment data, obligations, consents and history." /></div></div>
          )}
        </div>
      </div>

      <Modal open={modal === "add"} onClose={() => setModal("none")} title="Add employee" description="Create a new employee record. They’ll appear in the roster immediately.">
        <EmployeeForm submitLabel="Add employee" onSubmit={addEmployee} onCancel={() => setModal("none")} />
      </Modal>
      <Modal open={modal === "edit"} onClose={() => { setModal("none"); setEditing(null); }} title="Edit employee" description={editing ? `Amend ${editing.name}’s employment data.` : ""}>
        {editing && <EmployeeForm initial={editing} submitLabel="Save changes" onSubmit={editEmployee} onCancel={() => { setModal("none"); setEditing(null); }} />}
      </Modal>
      <Modal open={modal === "import"} onClose={() => setModal("none")} title="Import roster" description="Bulk-create or update employees from a CSV." size="lg">
        <ImportDialog onApply={applyImport} onClose={() => setModal("none")} />
      </Modal>
    </div>
  );
}
