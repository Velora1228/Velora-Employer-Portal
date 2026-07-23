"use client";

/* Overview-dashboard summary for the ML module. Answers "Which model is
   currently making decisions?" — reuses the models list query (no new
   endpoint/hook), picks the active version, and renders the shared SummaryTile.
   Status first (the active model / "No active model"), kind second. */

import { SummaryTile } from "@/admin/shared";
import { useModels, type ModelVersion } from "./api";

const KIND: Record<ModelVersion["model_kind"], string> = {
  heuristic: "Heuristic",
  trained_global: "Trained · global",
  trained_calibrated: "Trained · calibrated",
};

export function MlSummary() {
  const { data, isLoading, isError } = useModels();
  const active = (data ?? []).find((m) => m.status === "active");
  return (
    <SummaryTile
      href="/admin/ml"
      label="Decisioning model"
      headline={isLoading ? "…" : isError ? "Unavailable" : active ? active.version_label : "No active model"}
      caption={isError ? "Couldn’t load" : active ? `${KIND[active.model_kind] ?? active.model_kind} · scoring` : "nothing is scoring"}
      tone={isError ? "neutral" : active ? "positive" : "caution"}
    />
  );
}
