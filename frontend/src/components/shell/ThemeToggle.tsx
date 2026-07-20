"use client";

import { Sun, Moon } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import c from "./controls.module.css";

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = usePortal();
  const next = resolvedTheme === "dark" ? "light" : "dark";
  return (
    <button
      className={`${c.ctrl} ${c.ctrlIcon}`}
      onClick={() => setTheme(next)}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
    >
      {resolvedTheme === "dark" ? <Sun aria-hidden strokeWidth={2} /> : <Moon aria-hidden strokeWidth={2} />}
    </button>
  );
}
