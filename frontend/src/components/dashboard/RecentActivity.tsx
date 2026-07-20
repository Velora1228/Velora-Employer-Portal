"use client";

import { Activity, UserPlus, PencilLine, UserMinus, Upload, History, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ActivityEvent, ActivityKind } from "@/lib/types";
import { relativeTime, count as fmtCount } from "@/lib/format";
import { Widget } from "@/components/ui/Widget";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/ui/EmptyState";
import s from "./dashboard.module.css";

const KIND_ICON: Record<ActivityKind, LucideIcon> = {
  employee_added: UserPlus,
  employee_updated: PencilLine,
  employee_deactivated: UserMinus,
  roster_imported: Upload,
  history_event: History,
  consent_updated: ShieldCheck,
};

export function RecentActivity({ items, now }: { items: ActivityEvent[]; now: Date }) {
  return (
    <Widget title="Recent activity" icon={Activity} action={{ label: "View roster", href: "/roster" }} className={s.wActivity} flush>
      {items.length === 0 ? (
        <EmptyState icon={Activity} title="No recent activity" description="Roster changes, imports and employment updates will appear here." />
      ) : (
        <div className={s.timeline}>
          {items.map((e) => {
            const Icon = KIND_ICON[e.kind];
            return (
              <div key={e.id} className={s.event}>
                <span className={s.eventRail} aria-hidden>
                  <span className={s.eventDot}><Icon strokeWidth={2} /></span>
                  <span className={s.eventLine} />
                </span>
                <div className={s.eventBody}>
                  <span className={s.eventText}>{e.summary}</span>
                  <span className={s.eventMeta}>{e.actor} · {relativeTime(e.at, now)}</span>
                  {e.import_stats && (
                    <span className={s.eventImport}>
                      <StatusPill tone="positive" dot>{fmtCount(e.import_stats.created)} added</StatusPill>
                      <StatusPill tone="neutral" dot>{fmtCount(e.import_stats.updated)} updated</StatusPill>
                      {e.import_stats.failed > 0 && (
                        <StatusPill tone="critical" dot>{fmtCount(e.import_stats.failed)} failed</StatusPill>
                      )}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Widget>
  );
}
