"use client";

import { useState } from "react";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { CommandPalette } from "./CommandPalette";
import s from "./AppShell.module.css";

export function AppShell({ children }: { children: React.ReactNode }) {
  const [navOpen, setNavOpen] = useState(false);

  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <div className={s.shell}>
        <Sidebar open={navOpen} onClose={() => setNavOpen(false)} />
        {navOpen && (
          <button
            className={s.backdrop}
            aria-label="Close navigation"
            onClick={() => setNavOpen(false)}
          />
        )}
        <div className={s.mainCol}>
          <Topbar onMenu={() => setNavOpen(true)} />
          <main id="main" className={s.content}>{children}</main>
        </div>
      </div>
      <CommandPalette />
    </>
  );
}
