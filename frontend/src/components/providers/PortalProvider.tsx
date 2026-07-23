"use client";

import {
  createContext, useContext, useCallback, useEffect, useMemo, useRef, useState,
} from "react";
import { useAuth, type SessionUser } from "@/shared";
import type { OperationsData, Tenant } from "@/lib/types";
import type { Role, Viewer } from "@/lib/permissions";
import {
  DEFAULT_ROLE, TENANT, VIEWERS, NOW, getOperationsData, type Scenario,
} from "@/lib/fixtures";

export type UIState = "ready" | "loading" | "error";
export type ThemeChoice = "light" | "dark" | "system";
const AS_OF_TODAY = "2026-07-20";

interface PortalCtx {
  tenant: Tenant;
  now: Date;
  viewer: Viewer;
  setRole: (r: Role) => void;
  scenario: Scenario;
  setScenario: (s: Scenario) => void;
  stale: boolean;
  setStale: (b: boolean) => void;
  uiState: UIState;
  setUIState: (s: UIState) => void;
  reload: () => void;
  data: OperationsData;
  asOf: string;
  setAsOf: (d: string) => void;
  isHistorical: boolean;
  theme: ThemeChoice;
  setTheme: (t: ThemeChoice) => void;
  resolvedTheme: "light" | "dark";
  cmdkOpen: boolean;
  setCmdkOpen: (b: boolean) => void;
}

const Ctx = createContext<PortalCtx | null>(null);

export function usePortal(): PortalCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("usePortal must be used within PortalProvider");
  return ctx;
}

function systemDark(): boolean {
  return typeof window !== "undefined" &&
    window.matchMedia("(prefers-color-scheme: dark)").matches;
}

/* Map the live session (from the shared AuthProvider) onto the Viewer shape the
   employer UI already consumes, so no downstream component changes. GAPs vs the
   old fixture identity: /auth/me carries no display name yet, so `name` falls
   back to the email; `role` is the backend UserRole string, which is 1:1 with
   the frontend Role union for tenant users (a super_admin never reaches this
   provider — RequireEmployer redirects it to /admin before mount). */
function sessionToViewer(u: SessionUser): Viewer {
  return { role: u.role as Role, email: u.email, name: u.email };
}

export function PortalProvider({ children }: { children: React.ReactNode }) {
  const [role, setRole] = useState<Role>(DEFAULT_ROLE);
  const [scenario, setScenario] = useState<Scenario>("healthy");
  const [stale, setStale] = useState(false);
  const [uiState, setUIState] = useState<UIState>("ready");
  const [asOf, setAsOf] = useState<string>(AS_OF_TODAY);
  const [theme, setThemeState] = useState<ThemeChoice>("system");
  const [resolvedTheme, setResolvedTheme] = useState<"light" | "dark">("light");
  const [cmdkOpen, setCmdkOpen] = useState(false);
  const reloadTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Identity now comes from the live session. The RequireEmployer guard above
  // this provider guarantees `user` is present; VIEWERS[role] is only a
  // defensive fallback (never rendered in practice). `role`/`setRole` remain in
  // the context (dormant) for a future impersonation affordance; the demo role
  // switcher that drove them is hidden (see DemoControls).
  const { user } = useAuth();
  const viewer = user ? sessionToViewer(user) : VIEWERS[role];
  const tenant: Tenant = {
    ...TENANT,
    company_id: user?.companyId ?? TENANT.company_id,
  };
  const data = useMemo(() => getOperationsData(scenario, stale), [scenario, stale]);

  /* ---- Theme: read persisted choice, resolve, reflect on <html> --------- */
  useEffect(() => {
    const stored = localStorage.getItem("velora-theme") as ThemeChoice | null;
    if (stored) setThemeState(stored);
  }, []);

  useEffect(() => {
    const apply = () => {
      const resolved = theme === "system" ? (systemDark() ? "dark" : "light") : theme;
      setResolvedTheme(resolved);
      document.documentElement.dataset.theme = resolved;
    };
    apply();
    if (theme === "system") {
      const mq = window.matchMedia("(prefers-color-scheme: dark)");
      mq.addEventListener("change", apply);
      return () => mq.removeEventListener("change", apply);
    }
  }, [theme]);

  const setTheme = useCallback((t: ThemeChoice) => {
    setThemeState(t);
    localStorage.setItem("velora-theme", t);
  }, []);

  /* ---- Simulated refetch (loading -> ready) ----------------------------- */
  const reload = useCallback(() => {
    if (reloadTimer.current) clearTimeout(reloadTimer.current);
    setUIState("loading");
    reloadTimer.current = setTimeout(() => setUIState("ready"), 650);
  }, []);

  /* ---- Changing as-of re-scopes: brief loading, announced --------------- */
  const onSetAsOf = useCallback((d: string) => {
    setAsOf(d);
    reload();
  }, [reload]);

  const value: PortalCtx = {
    tenant,
    now: NOW,
    viewer,
    setRole: (r) => { setRole(r); reload(); },
    scenario,
    setScenario: (s) => { setScenario(s); reload(); },
    stale,
    setStale: (b) => { setStale(b); reload(); },
    uiState,
    setUIState,
    reload,
    data,
    asOf,
    setAsOf: onSetAsOf,
    isHistorical: asOf !== AS_OF_TODAY,
    theme,
    setTheme,
    resolvedTheme,
    cmdkOpen,
    setCmdkOpen,
  };

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
