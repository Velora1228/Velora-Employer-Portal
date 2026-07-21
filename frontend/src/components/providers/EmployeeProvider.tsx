"use client";

/* ============================================================================
   EmployeeProvider — deliberately THIN. It owns only session + application
   state: the signed-in employee (the auth seam), the mock data scenario/stale
   selectors, global UI state (loading/error), the refresh mechanism, theme,
   and the command-palette flag.

   It intentionally does NOT own domain data. Every surface reads its own typed
   view models through the per-surface hooks in `components/employee/hooks.ts`,
   which call the lib getters. That keeps this provider small forever and makes
   the FastAPI swap a change to the hooks alone — never to this file or the UI.

   AUTH SEAM: `employee` comes from `getCurrentEmployee()` (mock). When real
   auth lands, hydrate it from the session / a server component here; nothing
   else in the portal changes.
   ========================================================================== */

import { createContext, useContext, useCallback, useRef, useState } from "react";
import { useThemeController, type ThemeChoice } from "@/lib/useThemeController";
import { getCurrentEmployee, NOW, type EmployeeScenario } from "@/lib/employee/fixtures";
import type { EmployeeSelf } from "@/lib/employee/types";

export type EmployeeUIState = "ready" | "loading" | "error";

interface EmployeeCtx {
  employee: EmployeeSelf;
  now: Date;
  scenario: EmployeeScenario;
  setScenario: (s: EmployeeScenario) => void;
  stale: boolean;
  setStale: (b: boolean) => void;
  uiState: EmployeeUIState;
  setUIState: (s: EmployeeUIState) => void;
  reload: () => void;
  theme: ThemeChoice;
  setTheme: (t: ThemeChoice) => void;
  resolvedTheme: "light" | "dark";
  cmdkOpen: boolean;
  setCmdkOpen: (b: boolean) => void;
}

const Ctx = createContext<EmployeeCtx | null>(null);

export function useEmployee(): EmployeeCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useEmployee must be used within EmployeeProvider");
  return ctx;
}

export function EmployeeProvider({ children }: { children: React.ReactNode }) {
  const [scenario, setScenario] = useState<EmployeeScenario>("healthy");
  const [stale, setStale] = useState(false);
  const [uiState, setUIState] = useState<EmployeeUIState>("ready");
  const [cmdkOpen, setCmdkOpen] = useState(false);
  const reloadTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const { theme, setTheme, resolvedTheme } = useThemeController();

  const reload = useCallback(() => {
    if (reloadTimer.current) clearTimeout(reloadTimer.current);
    setUIState("loading");
    reloadTimer.current = setTimeout(() => setUIState("ready"), 650);
  }, []);

  const value: EmployeeCtx = {
    employee: getCurrentEmployee(),
    now: NOW,
    scenario,
    setScenario: (s) => { setScenario(s); reload(); },
    stale,
    setStale: (b) => { setStale(b); reload(); },
    uiState,
    setUIState,
    reload,
    theme,
    setTheme,
    resolvedTheme,
    cmdkOpen,
    setCmdkOpen,
  };

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
