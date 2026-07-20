"use client";

import { useState } from "react";
import type { EmployeeProfile, EmploymentType } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import s from "./roster.module.css";

export interface EmployeeFormValues {
  name: string;
  external_id: string;
  department: string;
  job_role: string;
  work_location: string;
  employment_type: EmploymentType;
  gross_salary: number;
  net_salary: number;
  date_of_joining: string;
}

const DEPARTMENTS = ["Warehouse", "Logistics", "Sales", "Finance", "Support", "Operations"];

export function EmployeeForm({
  initial, submitLabel, onSubmit, onCancel,
}: {
  initial?: EmployeeProfile;
  submitLabel: string;
  onSubmit: (v: EmployeeFormValues) => void;
  onCancel: () => void;
}) {
  const [v, setV] = useState<EmployeeFormValues>({
    name: initial?.name ?? "",
    external_id: initial?.external_id ?? "",
    department: initial?.department ?? "Warehouse",
    job_role: initial?.job_role ?? "",
    work_location: initial?.work_location ?? "Chicago HQ",
    employment_type: initial?.employment_type ?? "full_time",
    gross_salary: initial?.gross_salary ?? 0,
    net_salary: initial?.net_salary ?? 0,
    date_of_joining: initial?.date_of_joining ?? "2026-07-20",
  });
  const set = <K extends keyof EmployeeFormValues>(k: K, val: EmployeeFormValues[K]) => setV((p) => ({ ...p, [k]: val }));
  const valid = v.name.trim() && v.external_id.trim() && v.job_role.trim() && v.gross_salary > 0 && v.net_salary > 0;

  return (
    <form className={s.form} onSubmit={(e) => { e.preventDefault(); if (valid) onSubmit(v); }}>
      <div className={s.formGrid}>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-name">Full name</label>
          <input id="ef-name" className={s.input} value={v.name} onChange={(e) => set("name", e.target.value)} required />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-ext">Employee ID</label>
          <input id="ef-ext" className={s.input} value={v.external_id} onChange={(e) => set("external_id", e.target.value)} readOnly={!!initial} required placeholder="NW-0000" />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-role">Job role</label>
          <input id="ef-role" className={s.input} value={v.job_role} onChange={(e) => set("job_role", e.target.value)} required />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-dept">Department</label>
          <select id="ef-dept" className={s.selectInput} value={v.department} onChange={(e) => set("department", e.target.value)}>
            {DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-type">Employment type</label>
          <select id="ef-type" className={s.selectInput} value={v.employment_type} onChange={(e) => set("employment_type", e.target.value as EmploymentType)}>
            <option value="full_time">Full-time</option>
            <option value="contract">Contract</option>
            <option value="part_time">Part-time</option>
          </select>
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-loc">Work location</label>
          <input id="ef-loc" className={s.input} value={v.work_location} onChange={(e) => set("work_location", e.target.value)} />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-gross">Gross salary (annual)</label>
          <input id="ef-gross" className={s.input} type="number" min={0} step={1000} value={v.gross_salary || ""} onChange={(e) => set("gross_salary", Number(e.target.value))} required />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-net">Net salary (annual)</label>
          <input id="ef-net" className={s.input} type="number" min={0} step={1000} value={v.net_salary || ""} onChange={(e) => set("net_salary", Number(e.target.value))} required />
        </div>
        <div className={s.field}>
          <label className={s.fieldLabel} htmlFor="ef-join">Date of joining</label>
          <input id="ef-join" className={s.input} type="date" value={v.date_of_joining} onChange={(e) => set("date_of_joining", e.target.value)} />
        </div>
      </div>
      <div className={s.formButtons}>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={!valid}>{submitLabel}</Button>
      </div>
      <p className={s.previewNote}>Preview — updates the roster on screen but isn’t persisted to the backend.</p>
    </form>
  );
}
