"use client";

/* ML Platform data layer — READ-ONLY model registry (this slice).
   GET /models returns full ModelVersionRead records (incl. metrics_json), so
   the registry detail renders from the selected list item — no per-id fetch.
   No mutations here: train/create/promote/retire/calibrate belong to later
   slices. */

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/shared";

export type ModelStatus = "shadow" | "active" | "retired";
export type ModelKind = "heuristic" | "trained_global" | "trained_calibrated";

export interface ModelVersion {
  id: string;
  version_label: string;
  model_kind: ModelKind;
  status: ModelStatus;
  company_id: string | null;
  trained_at: string | null;
  training_data_snapshot_ref: string | null;
  metrics_json: Record<string, unknown> | null;
  artifact_uri: string | null;
  feature_lib_version: string | null;
  created_at: string;
}

interface ModelVersionListWire {
  items: ModelVersion[];
}

export const modelKeys = {
  list: () => ["models", "list"] as const,
};

export function useModels() {
  return useQuery({
    queryKey: modelKeys.list(),
    queryFn: () => apiFetch<ModelVersionListWire>("/models"),
    select: (d) => d.items,
  });
}
