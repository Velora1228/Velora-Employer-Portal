"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Bell, Sparkles, FileSignature, ShieldAlert, TriangleAlert, CircleCheck, Info,
  Landmark, CalendarClock, ScrollText, MessageSquareText, ArrowRight, RotateCw, type LucideIcon,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { relativeTime } from "@/lib/format";
import { LOCALE } from "@/lib/employee/fixtures";
import { NOTIFICATION_META } from "@/lib/employee/labels";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeNotifications } from "@/components/employee/hooks";
import type { EmployeeNotification, EmployeeNotificationKind } from "@/lib/employee/types";
import s from "./notifications.module.css";

const KIND_ICON: Record<EmployeeNotificationKind, LucideIcon> = {
  offer_modified: Sparkles,
  agreement_ready: FileSignature,
  consent_expiring: ShieldAlert,
  action_required: TriangleAlert,
  request_approved: CircleCheck,
  request_rejected: Info,
  disbursed: Landmark,
  deduction_tomorrow: CalendarClock,
  payment_missed: TriangleAlert,
  policy_updated: ScrollText,
  message_hr: MessageSquareText,
};

export function NotificationsView() {
  const { now, uiState, reload, scenario, stale } = useEmployee();
  const { data } = useEmployeeNotifications();
  const router = useRouter();

  const [readIds, setReadIds] = useState<Set<string>>(new Set());
  useEffect(() => { setReadIds(new Set()); }, [scenario, stale]);

  const isRead = (n: EmployeeNotification) => n.read || readIds.has(n.id);
  const markRead = (id: string) => setReadIds((prev) => new Set(prev).add(id));

  const actions = useMemo(() => data.notifications.filter((n) => n.actionRequired), [data.notifications]);
  const updates = useMemo(() => data.notifications.filter((n) => !n.actionRequired), [data.notifications]);
  const unreadUpdates = updates.filter((n) => !isRead(n));

  const go = (href: string, id: string) => { markRead(id); router.push(href); };
  const markAll = () => setReadIds(new Set(data.notifications.map((n) => n.id)));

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
        <Skeleton width="100%" height="18rem" radius="var(--radius-xl)" />
      </div>
    );
  }

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Notifications</h2>
        <p className={s.introSub}>Updates about your requests and repayments — and anything that needs your response. Nothing here is urgent unless it says so.</p>
      </div>

      {actions.length > 0 && (
        <Widget title="Needs you" icon={Bell} count={actions.length}>
          <div className={s.actions}>
            {actions.map((n) => {
              const tone = NOTIFICATION_META[n.kind].tone === "brand" ? "brand" : "caution";
              const Icon = KIND_ICON[n.kind];
              return (
                <div key={n.id} className={s.action} data-tone={tone}>
                  <span className={s.actionIcon} aria-hidden><Icon /></span>
                  <div className={s.actionBody}>
                    <p className={s.actionTitle}>{n.title}</p>
                    <p className={s.actionText}>{n.body}</p>
                  </div>
                  {n.action && (
                    <Button variant={tone === "brand" ? "primary" : "secondary"} size="sm" onClick={() => go(n.action!.href, n.id)}>
                      {n.action.label}
                    </Button>
                  )}
                </div>
              );
            })}
          </div>
        </Widget>
      )}

      <Widget
        title="Updates"
        icon={ScrollText}
        flush
        headerExtra={
          <button className={s.markAll} onClick={markAll} disabled={unreadUpdates.length === 0}>
            Mark all as read
          </button>
        }
      >
        {updates.length === 0 ? (
          <div className={s.empty}>
            <span className={s.emptyIcon}><CircleCheck aria-hidden /></span>
            <p className={s.emptyTitle}>You’re all caught up</p>
            <p className={s.emptyText}>Updates about your requests and repayments will appear here.</p>
          </div>
        ) : (
          <div className={s.list}>
            {updates.map((n) => {
              const unread = !isRead(n);
              const Icon = KIND_ICON[n.kind];
              return (
                <div key={n.id} className={s.item} data-unread={unread}>
                  <span className={s.itemIcon} data-tone={NOTIFICATION_META[n.kind].tone} aria-hidden><Icon /></span>
                  <div className={s.itemBody}>
                    <span className={s.itemTop}>
                      <span className={s.itemTitle}>{n.title}</span>
                      {unread && <span className={s.newTag}>New</span>}
                    </span>
                    <span className={s.itemText}>{n.body}</span>
                    <span className={s.itemTime}>{relativeTime(n.at, now, LOCALE)}</span>
                  </div>
                  <span className={s.itemActions}>
                    {n.action && (
                      <button className={s.rowLink} onClick={() => go(n.action!.href, n.id)}>{n.action.label}<ArrowRight aria-hidden /></button>
                    )}
                    {unread && <button className={s.rowRead} onClick={() => markRead(n.id)}>Mark read</button>}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </Widget>
    </div>
  );
}
