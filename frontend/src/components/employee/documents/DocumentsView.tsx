"use client";

import {
  FileText, CalendarClock, Receipt, ScrollText, ShieldCheck, Download, TriangleAlert, RotateCw, Info,
  FolderOpen, type LucideIcon,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { shortDate } from "@/lib/format";
import { LOCALE } from "@/lib/employee/fixtures";
import { DOCUMENT_KIND_LABEL } from "@/lib/employee/labels";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeDocuments } from "@/components/employee/hooks";
import type { EmployeeDocument, EmployeeDocumentKind } from "@/lib/employee/types";
import s from "./documents.module.css";

const KIND_ICON: Record<EmployeeDocumentKind, LucideIcon> = {
  agreement: FileText,
  schedule: CalendarClock,
  statement: Receipt,
  policy: ScrollText,
  consent_record: ShieldCheck,
};

const GROUPS: { id: string; label: string; icon: LucideIcon; kinds: EmployeeDocumentKind[] }[] = [
  { id: "advance", label: "Advance documents", icon: FileText, kinds: ["agreement", "schedule", "statement"] },
  { id: "program", label: "Program & privacy", icon: ScrollText, kinds: ["policy"] },
  { id: "records", label: "Your records", icon: ShieldCheck, kinds: ["consent_record"] },
];

/* Honest simulated download — generates a plain-text placeholder client-side.
   No real document exists yet; the file itself says so. */
function downloadPlaceholder(doc: EmployeeDocument) {
  const body =
    `VELORA — ${DOCUMENT_KIND_LABEL[doc.kind]}\n${doc.title}\nDated: ${shortDate(doc.date, LOCALE)}\n\n` +
    `This is a preview placeholder. Your real document will be available to download here once the program is live.`;
  const blob = new Blob([body], { type: "text/plain" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${doc.title.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}.txt`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function DocumentsView() {
  const { uiState, reload } = useEmployee();
  const { data } = useEmployeeDocuments();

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
        <div className={s.intro}><Skeleton width="12rem" height="1.4rem" /><Skeleton width="28rem" height="1rem" /></div>
        <Skeleton width="100%" height="12rem" radius="var(--radius-xl)" />
        <Skeleton width="100%" height="10rem" radius="var(--radius-xl)" />
      </div>
    );
  }

  const groups = GROUPS
    .map((g) => ({ ...g, docs: data.documents.filter((d) => g.kinds.includes(d.kind)) }))
    .filter((g) => g.docs.length > 0);

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Documents</h2>
        <p className={s.introSub}>Your agreements, repayment schedules and program terms — download a copy whenever you need one.</p>
      </div>

      {groups.length === 0 ? (
        <EmptyState icon={FolderOpen} title="No documents yet"
          description="When you take an advance, your agreement and repayment schedule will appear here to download." />
      ) : (
        groups.map((g) => (
          <Widget key={g.id} title={g.label} icon={g.icon} count={g.docs.length} flush>
            <div className={s.list}>
              {g.docs.map((doc) => {
                const Icon = KIND_ICON[doc.kind];
                return (
                  <div key={doc.id} className={s.doc}>
                    <span className={s.docIcon} data-kind={doc.kind} aria-hidden><Icon /></span>
                    <span className={s.docBody}>
                      <span className={s.docTitle}>{doc.title}</span>
                      <span className={s.docMeta}>
                        {DOCUMENT_KIND_LABEL[doc.kind]}
                        <span className={s.docDot} aria-hidden>·</span>{shortDate(doc.date, LOCALE)}
                        <span className={s.docDot} aria-hidden>·</span>{doc.size_kb} KB
                      </span>
                    </span>
                    <span className={s.docAction}>
                      <Button variant="secondary" size="sm" icon={Download} onClick={() => downloadPlaceholder(doc)}
                        aria-label={`Download ${doc.title}`}>Download</Button>
                    </span>
                  </div>
                );
              })}
            </div>
          </Widget>
        ))
      )}

      <p className={s.note}>
        <Info aria-hidden />
        <span>These are preview copies. Once the program is live, your signed agreements and official statements will download here as PDFs.</span>
      </p>
    </div>
  );
}
