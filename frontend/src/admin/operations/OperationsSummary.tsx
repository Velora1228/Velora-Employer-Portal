"use client";

/* Overview-dashboard summary for the operations module. Answers "Does the
   platform require attention right now?" — reuses the alerts query (no new
   endpoint/hook) and renders the shared SummaryTile. Status first
   ("All clear" / "Needs attention"), alert count second. */

import { SummaryTile } from "@/admin/shared";
import { useAlerts } from "./api";

export function OperationsSummary() {
  const { data, isLoading, isError } = useAlerts();
  const alerts = data ?? [];
  const n = alerts.length;
  const hasCritical = alerts.some((a) => a.severity === "critical");
  return (
    <SummaryTile
      href="/admin/operations"
      label="Operations"
      headline={isLoading ? "…" : isError ? "Unavailable" : n === 0 ? "All clear" : "Needs attention"}
      caption={isError ? "Couldn’t load" : n === 0 ? "no open alerts" : `${n} open alert${n > 1 ? "s" : ""}`}
      tone={isError ? "neutral" : n === 0 ? "positive" : hasCritical ? "critical" : "caution"}
    />
  );
}
