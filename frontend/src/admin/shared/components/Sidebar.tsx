"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";
import { X } from "lucide-react";
import { ADMIN_NAV } from "../nav";
import s from "./Sidebar.module.css";

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();

  const isActive = (href: string) =>
    href === "/admin" ? pathname === "/admin" : pathname.startsWith(href);

  return (
    <aside className={s.sidebar} data-open={open} aria-label="Primary">
      <div className={s.lockup}>
        <span className={s.mark} aria-hidden>V</span>
        <span className={s.lockupText}>
          <span className={s.word}>Velora</span>
          <span className={s.sub}>Admin console</span>
        </span>
        <button className={s.closeBtn} onClick={onClose} aria-label="Close navigation">
          <X aria-hidden />
        </button>
      </div>

      <nav className={s.nav}>
        {ADMIN_NAV.map((item) => {
          const Icon = item.icon;
          if (item.reserved) {
            return (
              <div
                key={item.id}
                className={`${s.item} ${s.reserved}`}
                aria-disabled="true"
                title={item.hint}
              >
                <Icon aria-hidden strokeWidth={2} />
                <span className={s.itemLabel}>{item.label}</span>
                <span className={s.soon}>Soon</span>
              </div>
            );
          }
          return (
            <Link
              key={item.id}
              href={item.href}
              className={s.item}
              data-active={isActive(item.href)}
              aria-current={isActive(item.href) ? "page" : undefined}
              onClick={onClose}
            >
              <Icon aria-hidden strokeWidth={2} />
              <span className={s.itemLabel}>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className={s.foot}>
        <span className={s.footMark}>
          <span className={s.footDot} aria-hidden />
          Velora Platform
        </span>
        <span className={s.footEnv}>Internal · Super-admin</span>
      </div>
    </aside>
  );
}
