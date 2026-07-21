"use client";

import { usePathname } from "next/navigation";
import { Menu, Search } from "lucide-react";
import { navTitle } from "@/lib/employee/nav";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { NotificationBell } from "./NotificationBell";
import { EmployeePreviewControls } from "./EmployeePreviewControls";
import { EmployeeThemeToggle } from "./EmployeeThemeToggle";
import { EmployeeUserMenu } from "./EmployeeUserMenu";
import c from "@/components/shell/controls.module.css";
import t from "@/components/shell/Topbar.module.css";

export function EmployeeTopbar({ onMenu }: { onMenu: () => void }) {
  const pathname = usePathname();
  const title = navTitle(pathname);
  const { setCmdkOpen } = useEmployee();

  return (
    <div className={t.stickyWrap}>
      <header className={t.topbar}>
        <button className={t.menuBtn} onClick={onMenu} aria-label="Open navigation">
          <Menu aria-hidden />
        </button>
        <div className={t.heading}>
          <span className={t.crumb}>Velora</span>
          <h1 className={t.pageTitle}>{title}</h1>
        </div>

        <div className={t.spacer} />

        <div className={t.right}>
          <span className={t.searchWrap}>
            <button className={c.search} onClick={() => setCmdkOpen(true)} aria-label="Search (Command or Control K)">
              <Search aria-hidden strokeWidth={2} />
              <span className={c.searchText}>Search…</span>
              <span className={c.kbd}><kbd>⌘</kbd><kbd>K</kbd></span>
            </button>
          </span>

          <NotificationBell />
          <span className={t.sep} aria-hidden />
          <EmployeePreviewControls />
          <EmployeeThemeToggle />
          <EmployeeUserMenu />
        </div>
      </header>
    </div>
  );
}
