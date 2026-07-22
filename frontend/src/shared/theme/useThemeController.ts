"use client";

/* ============================================================================
   Platform-wide light/dark theme primitive — now the SINGLE canonical copy,
   living in the project-wide `@/shared` layer (the extraction home this file's
   prior "frozen duplicate" marker pointed at). The admin portal consumes it via
   the shared barrel.

   Two behaviorally-equivalent copies remain, NOT yet consolidated here because
   consolidating them touches those portals (out of scope for a pure infra lift):
     · the employer portal's inline theme state in
       `src/components/providers/PortalProvider.tsx`
     · the unmerged Employee Portal branch's `src/lib/useThemeController.ts`
   They are kept identical by CONTRACT, not shared code: same `velora-theme`
   localStorage key, same `data-theme` attribute on <html>, same pre-paint
   resolution in the root layout (src/app/layout.tsx).

   ADOPTION TRIGGER: when a portal's auth/theme wiring is next touched (employer
   auth = S1.3), re-point that portal at THIS primitive and delete its copy.
   Any *functional* theme change must be made here only. See
   docs/admin/Architecture.md §11 for the authoritative contract.
   ========================================================================== */

import { useCallback, useEffect, useState } from "react";

export type ThemeChoice = "light" | "dark" | "system";

function systemDark(): boolean {
  return (
    typeof window !== "undefined" &&
    window.matchMedia("(prefers-color-scheme: dark)").matches
  );
}

export function useThemeController() {
  const [theme, setThemeState] = useState<ThemeChoice>("system");
  const [resolvedTheme, setResolvedTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    const stored = localStorage.getItem("velora-theme") as ThemeChoice | null;
    if (stored) setThemeState(stored);
  }, []);

  useEffect(() => {
    const apply = () => {
      const resolved =
        theme === "system" ? (systemDark() ? "dark" : "light") : theme;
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

  return { theme, setTheme, resolvedTheme };
}
