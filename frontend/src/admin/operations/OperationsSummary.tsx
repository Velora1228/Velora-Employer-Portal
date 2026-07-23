"use client";

/* Overview-dashboard summary for the operations module. Answers "Does the
   platform require attention right now?" — reuses the alerts query (no new
   endpoint/hook) and renders the shared SummaryTile. Status first
   ("All clear" / "Needs attention"), alert count second. */

import { SummaryTile } from "@/admin/shared";
import { useAlerts } from "./api";
import { platformAttention } from "./status";

export function OperationsSummary() {
  const { data, isLoading, isError } = useAlerts();
  const st = platformAttention(data ?? []);
  return (
    <SummaryTile
      href="/admin/operations"
      label="Operations"
      headline={isLoading ? "…" : isError ? "Unavailable" : st.headline}
      caption={isError ? "Couldn’t load" : st.detail}
      tone={isError ? "neutral" : st.tone}
    />
  );
}
