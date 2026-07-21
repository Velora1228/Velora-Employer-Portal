"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronDown, UserRound, SlidersHorizontal, LifeBuoy, LogOut } from "lucide-react";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useDismiss } from "@/lib/useDismiss";
import c from "@/components/shell/controls.module.css";
import t from "@/components/shell/Topbar.module.css";

function initials(name: string): string {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}

export function EmployeeUserMenu() {
  const { employee } = useEmployee();
  const [open, setOpen] = useState(false);
  const ref = useDismiss<HTMLDivElement>(open, () => setOpen(false));

  return (
    <div className={c.pop} ref={ref}>
      <button
        className={c.ctrl}
        data-open={open || undefined}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <span className={t.avatar} aria-hidden>{initials(employee.name)}</span>
        <span className={`${t.userName} ${t.hideSm}`}>{employee.name}</span>
        <ChevronDown className={c.chevron} aria-hidden />
      </button>
      {open && (
        <div className={`${c.panel} ${c.panelEnd}`} role="menu" aria-label="Account">
          <div className={t.userMeta}>
            <span className={t.userMetaName}>{employee.name}</span>
            <span className={t.userMetaMail}>{employee.email}</span>
          </div>
          <div className={c.divider} />
          <Link className={c.menuItem} role="menuitem" href="/employee/profile" onClick={() => setOpen(false)}><UserRound aria-hidden />Your profile</Link>
          <Link className={c.menuItem} role="menuitem" href="/employee/profile#preferences" onClick={() => setOpen(false)}><SlidersHorizontal aria-hidden />Preferences</Link>
          <Link className={c.menuItem} role="menuitem" href="/employee/help" onClick={() => setOpen(false)}><LifeBuoy aria-hidden />Support</Link>
          <div className={c.divider} />
          <Link className={c.menuItem} role="menuitem" data-danger="true" href="/employee/login"><LogOut aria-hidden />Sign out</Link>
        </div>
      )}
    </div>
  );
}
