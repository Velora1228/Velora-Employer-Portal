"use client";

/* ============================================================================
   ⚠️  FROZEN — INTENTIONAL TEMPORARY DUPLICATE — DO NOT EDIT INDEPENDENTLY  ⚠️

   This is a genuine platform-wide primitive (light/dark theme), functionally
   identical to `src/lib/useThemeController.ts` on the Employee Portal branch.
   It is vendored here so the Admin Portal is self-contained and builds on a
   plain `main` base without depending on unmerged Employee Portal work.

   This copy MUST NOT be edited in isolation. It is one of two intentional
   copies kept behaviorally identical by CONTRACT, not by shared code (same
   `velora-theme` localStorage key; same `data-theme` attribute on <html>;
   same pre-paint resolution in the root layout).

   EXTRACTION TRIGGER: the first time a *functional* change to theme behavior
   is required, the duplication ends. Do NOT modify this copy (or the other)
   to add behavior — instead consolidate both into the planned project-wide
   `src/shared/` layer and re-point all portals at the single primitive. See
   docs/admin/Architecture.md §11 for the authoritative contract and the
   extraction-trigger rule.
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
