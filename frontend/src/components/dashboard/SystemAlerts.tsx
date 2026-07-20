"use client";

import { Bell, Activity, FileWarning, Clock, CheckCircle2 } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { AlertKind, SystemAlert } from "@/lib/types";
import { SEVERITY_META, relativeTime } from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { EmptyState } from "@/components/ui/EmptyState";
import s from "./dashboard.module.css";

const KIND_ICON: Record<AlertKind, LucideIcon> = {
  monitoring: Activity,
  import: FileWarning,
  data_freshness: Clock,
};

export function SystemAlerts({ items, now }: { items: SystemAlert[]; now: Date }) {
  const unresolved = items.filter((a) => a.severity !== "info").length;
  return (
    <Widget title="Alerts" icon={Bell} count={items.length || undefined} className={s.wAlerts} flush>
      {items.length === 0 ? (
        <EmptyState icon={CheckCircle2} title="All clear" description="No monitoring findings or import issues to review." />
      ) : (
        <div className={s.list}>
          {items.map((a) => {
            const Icon = KIND_ICON[a.kind];
            const tone = SEVERITY_META[a.severity].tone;
            return (
              <div key={a.id} className={s.alert}>
                <span className={s.alertIcon} data-tone={tone} aria-label={SEVERITY_META[a.severity].label}>
                  <Icon aria-hidden strokeWidth={2} />
                </span>
                <div className={s.alertBody}>
                  <span className={s.alertTitle}>{a.title}</span>
                  <span className={s.alertDetail}>{a.detail}</span>
                  <span className={s.alertTime}>{relativeTime(a.at, now)}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}
      {unresolved > 0 && (
        <span className="visually-hidden">{unresolved} alerts need attention</span>
      )}
    </Widget>
  );
}
