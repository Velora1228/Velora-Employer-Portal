"use client";

import { Sun, Moon } from "lucide-react";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import c from "@/components/shell/controls.module.css";

export function EmployeeThemeToggle() {
  const { resolvedTheme, setTheme } = useEmployee();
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
