"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";
import { X } from "lucide-react";
import { visibleNav } from "@/lib/employee/nav";
import { EMPLOYER_NAME } from "@/lib/employee/fixtures";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import s from "@/components/shell/Sidebar.module.css";

function initials(name: string): string {
  return name.split(/\s+/).filter((w) => /[A-Za-z0-9]/.test(w)).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("");
}

export function EmployeeSidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();
  const { employee } = useEmployee();
  const groups = visibleNav(employee.capabilities);

  const isActive = (href: string) =>
    href === "/employee" ? pathname === "/employee" : pathname.startsWith(href);

  return (
    <aside className={s.sidebar} data-open={open} aria-label="Primary">
      <div className={s.lockup}>
        <span className={s.monogram} aria-hidden>{initials(EMPLOYER_NAME)}</span>
        <span className={s.lockupText}>
          <span className={s.company} title={EMPLOYER_NAME}>{EMPLOYER_NAME}</span>
          <span className={s.lockupSub}>Financial wellbeing</span>
        </span>
        <button className={s.closeBtn} onClick={onClose} aria-label="Close navigation">
          <X aria-hidden />
        </button>
      </div>

      <nav className={s.nav}>
        {groups.map((group) => (
          <div key={group.id} className={s.group}>
            {group.label && <p className={s.groupLabel}>{group.label}</p>}
            {group.items.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.href);
              return (
                <Link
                  key={item.id}
                  href={item.href}
                  className={s.item}
                  data-active={active}
                  aria-current={active ? "page" : undefined}
                  onClick={onClose}
                >
                  <Icon aria-hidden strokeWidth={2} />
                  <span className={s.itemLabel}>{item.label}</span>
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      <div className={s.foot}>
        <span className={s.footMark}>
          <span className={s.footDot} aria-hidden />
          Velora
        </span>
        <span className={s.footEnv}>Employee</span>
      </div>
    </aside>
  );
}
