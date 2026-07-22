"use client";

/* The admin shell: sidebar + topbar + a content region wrapped in the shell's
   error boundary. This is the reusable frame every future module renders into
   — modules provide page content only, never their own chrome. */

import { useState } from "react";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { ErrorBoundary } from "./ErrorBoundary";
import s from "./AppShell.module.css";

export function AppShell({ children }: { children: React.ReactNode }) {
  const [navOpen, setNavOpen] = useState(false);

  return (
    <div className={s.shell}>
      <Sidebar open={navOpen} onClose={() => setNavOpen(false)} />
      {navOpen && (
        <div className={s.scrim} onClick={() => setNavOpen(false)} aria-hidden />
      )}
      <div className={s.main}>
        <Topbar onMenu={() => setNavOpen(true)} />
        <main className={s.content}>
          <ErrorBoundary>{children}</ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
