"use client";

import { useRef, useState } from "react";
import { UploadCloud, AlertTriangle, CheckCircle2, FileSpreadsheet } from "lucide-react";
import type { ImportReport } from "@/lib/types";
import { SAMPLE_IMPORT_REPORT } from "@/lib/fixtures";
import { count as fmtCount } from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { Button } from "@/components/ui/Button";
import s from "./roster.module.css";

/** CSV import: select a file → validate-all report → atomic apply.
    Rendered inside a Modal; remounts fresh each time the modal opens. */
export function ImportDialog({ onApply, onClose }: { onApply: (r: ImportReport) => void; onClose: () => void }) {
  const [step, setStep] = useState<"select" | "review" | "done">("select");
  const [fileName, setFileName] = useState("");
  const [report, setReport] = useState<ImportReport | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const onFile = (name: string) => {
    setFileName(name);
    setReport(SAMPLE_IMPORT_REPORT); // validate-all (mock)
    setStep("review");
  };

  if (step === "done" && report) {
    return (
      <div className={s.importSuccess}>
        <span className={s.importSuccessIcon} aria-hidden><CheckCircle2 strokeWidth={2} /></span>
        <p className={s.dropTitle}>Import applied</p>
        <p className={s.importIntro} style={{ marginBottom: 0 }}>
          {fmtCount(report.created)} created and {fmtCount(report.updated)} updated. {report.failed} row{report.failed === 1 ? "" : "s"} were skipped and left unchanged.
        </p>
        <Button variant="primary" onClick={onClose} style={{ marginTop: "var(--space-sm)" }}>Done</Button>
      </div>
    );
  }

  if (step === "review" && report) {
    const hasFailures = report.failed > 0;
    return (
      <div>
        <p className={s.importIntro}>
          <strong style={{ color: "var(--ink)" }}>{fileName}</strong> validated — {fmtCount(report.total_rows)} rows.
          Review the outcome below, then apply. Validation is all-or-nothing per row; valid rows apply atomically and invalid rows are skipped.
        </p>
        <div className={s.reportSummary}>
          <div className={s.reportStat} data-tone="positive"><span className={s.reportStatValue} data-numeric>{fmtCount(report.created)}</span><span className={s.reportStatLabel}>Created</span></div>
          <div className={s.reportStat}><span className={s.reportStatValue} data-numeric>{fmtCount(report.updated)}</span><span className={s.reportStatLabel}>Updated</span></div>
          <div className={s.reportStat} data-tone={hasFailures ? "critical" : undefined}><span className={s.reportStatValue} data-numeric>{fmtCount(report.failed)}</span><span className={s.reportStatLabel}>Failed</span></div>
          <div className={s.reportStat}><span className={s.reportStatValue} data-numeric>{fmtCount(report.total_rows)}</span><span className={s.reportStatLabel}>Total rows</span></div>
        </div>
        {hasFailures && (
          <div className={s.reportCallout}>
            <AlertTriangle aria-hidden />
            <p className={s.reportCalloutText}>{report.failed} rows have errors and will be skipped. Fix them in the source file and re-upload to include them — the {fmtCount(report.created + report.updated)} valid rows can still be applied now.</p>
          </div>
        )}
        <div className={s.reportTableScroll}>
          <table className={s.reportTable}>
            <thead><tr><th>Row</th><th>Employee</th><th>Outcome</th><th>Detail</th></tr></thead>
            <tbody>
              {[...report.rows].sort((a, b) => (a.outcome === "failed" ? -1 : 1) - (b.outcome === "failed" ? -1 : 1)).map((r) => (
                <tr key={r.row}>
                  <td className={s.rownum}>{r.row}</td>
                  <td>{r.name}<br /><span style={{ color: "var(--faint)", fontSize: "var(--text-xs)" }}>{r.external_id}</span></td>
                  <td><StatusPill tone={r.outcome === "created" ? "positive" : r.outcome === "updated" ? "info" : "critical"} dot>{r.outcome}</StatusPill></td>
                  <td className={s.reportError}>{r.error ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className={s.importApply}>
          <p className={s.previewNote}>Preview — applying updates the roster on screen; not persisted.</p>
          <div className={s.formButtons}>
            <Button variant="ghost" onClick={() => setStep("select")}>Choose another file</Button>
            <Button variant="primary" onClick={() => { onApply(report); setStep("done"); }}>
              Apply {fmtCount(report.created + report.updated)} changes
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <p className={s.importIntro}>Upload a CSV of employees to bulk-create or update the roster. Every row is validated before anything is applied; you’ll review the outcome before committing.</p>
      <div className={s.dropzone}>
        <UploadCloud aria-hidden />
        <p className={s.dropTitle}>Choose a CSV file to import</p>
        <p className={s.dropHint}>Columns: employee_id, name, department, job_role, employment_type, gross_salary, net_salary…</p>
        <input ref={fileRef} className={s.fileInput} type="file" accept=".csv" id="import-file"
          onChange={(e) => onFile(e.target.files?.[0]?.name ?? "roster.csv")} />
        <div className={s.fileBtn}>
          <Button icon={FileSpreadsheet} variant="secondary" onClick={() => fileRef.current?.click()}>Select CSV file</Button>
        </div>
      </div>
    </div>
  );
}
