"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";
import { X } from "lucide-react";
import { NAV } from "@/lib/nav";
import { canAny } from "@/lib/permissions";
import { usePortal } from "@/components/providers/PortalProvider";
import s from "./Sidebar.module.css";

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter((w) => /[A-Za-z0-9]/.test(w))
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join("");
}

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();
  const { viewer, tenant } = usePortal();

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  return (
    <aside className={s.sidebar} data-open={open} aria-label="Primary">
      <div className={s.lockup}>
        <span className={s.monogram} aria-hidden>{initials(tenant.name)}</span>
        <span className={s.lockupText}>
          <span className={s.company} title={tenant.name}>{tenant.name}</span>
          <span className={s.lockupSub}>Employer portal</span>
        </span>
        <button className={s.closeBtn} onClick={onClose} aria-label="Close navigation">
          <X aria-hidden />
        </button>
      </div>

      <nav className={s.nav}>
        {NAV.map((group) => {
          const items = group.items.filter((i) => canAny(viewer, i.permissions));
          if (items.length === 0) return null;
          return (
            <div key={group.id} className={s.group}>
              {group.label && <p className={s.groupLabel}>{group.label}</p>}
              {items.map((item) => {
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
            </div>
          );
        })}
      </nav>

      <div className={s.foot}>
        <span className={s.footMark}>
          <span className={s.footDot} aria-hidden />
          Velora
        </span>
        <span className={s.footEnv}>v1 · Production</span>
      </div>
    </aside>
  );
}
