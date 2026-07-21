"use client";

import { useState } from "react";
import { EmployeeSidebar } from "./EmployeeSidebar";
import { EmployeeTopbar } from "./EmployeeTopbar";
import { EmployeeCommandPalette } from "./EmployeeCommandPalette";
import s from "@/components/shell/AppShell.module.css";

export function EmployeeShell({ children }: { children: React.ReactNode }) {
  const [navOpen, setNavOpen] = useState(false);

  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <div className={s.shell}>
        <EmployeeSidebar open={navOpen} onClose={() => setNavOpen(false)} />
        {navOpen && (
          <button
            className={s.backdrop}
            aria-label="Close navigation"
            onClick={() => setNavOpen(false)}
          />
        )}
        <div className={s.mainCol}>
          <EmployeeTopbar onMenu={() => setNavOpen(true)} />
          <main id="main" className={s.content}>{children}</main>
        </div>
      </div>
      <EmployeeCommandPalette />
    </>
  );
}
