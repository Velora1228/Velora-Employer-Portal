"use client";

/* ============================================================================
   Shared theme controller. Extracted verbatim from the employer PortalProvider
   theme logic so both portals behave identically without editing the employer
   provider. Same localStorage key ("velora-theme") and same `data-theme`
   attribute contract; the pre-paint script in the root layout resolves the
   initial theme for both trees, so switching portals never flashes.
   ========================================================================== */

import { useCallback, useEffect, useState } from "react";

export type ThemeChoice = "light" | "dark" | "system";

function systemDark(): boolean {
  return typeof window !== "undefined" &&
    window.matchMedia("(prefers-color-scheme: dark)").matches;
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

  return { theme, setTheme, resolvedTheme };
}
