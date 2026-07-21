"use client";

import Link from "next/link";
import { Bell } from "lucide-react";
import { useUnreadCounts } from "@/components/employee/hooks";
import c from "@/components/shell/controls.module.css";
import s from "./shell.module.css";

export function NotificationBell() {
  const { unread } = useUnreadCounts();
  const label = unread > 0 ? `Notifications, ${unread} unread` : "Notifications";
  return (
    <span className={s.bellWrap}>
      <Link className={`${c.ctrl} ${c.ctrlIcon}`} href="/employee/notifications" aria-label={label} title="Notifications">
        <Bell aria-hidden strokeWidth={2} />
      </Link>
      {unread > 0 && (
        <span className={s.badge} data-numeric aria-hidden>{unread > 9 ? "9+" : unread}</span>
      )}
    </span>
  );
}
