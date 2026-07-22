"use client";

/* ============================================================================
   Theme controller — TEMPORARILY VENDORED into the Admin Portal.

   This is a genuine platform-wide primitive (light/dark), functionally
   identical to `src/lib/useThemeController.ts` on the employee branch. It is
   vendored here so the Admin Portal is self-contained and builds on a plain
   `main` base without depending on unmerged Employee Portal work.

   Behavior stays consistent across portals by CONTRACT, not shared code: the
   same localStorage key ("velora-theme") and the same `data-theme` attribute
   on <html>. The pre-paint script in the root layout resolves the initial
   theme; this hook keeps it in sync afterward.

   TODO(shared-foundations): when a project-wide `src/shared/` layer is
   introduced (planned at the Employee-branch merge — see
   docs/admin/Architecture.md §11), delete this copy and re-point the import at
   the single shared primitive. Do NOT let this fork drift in the meantime.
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
