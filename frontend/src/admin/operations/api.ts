"use client";

/* Operations data layer — READ-ONLY (this slice).
   Two reads answer "does the platform need attention right now?":
   monitoring alerts + outcome-label pipeline coverage. No maintenance actions
   (recompute / label-generate / monitoring-evaluate triggers) — those are a
   later Operations slice. Queries are independent so one failing (e.g. coverage
   before any label definition exists) never blanks the other. */

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/shared";

export interface OutcomeAlert {
  id: string;
  as_of: string;
  alert_type: string;
  severity: string; // "info" | "warning" | "critical" (backend is a plain str)
  metric: string | null;
  value: number | null;
  threshold: number | null;
  detail_json: Record<string, unknown> | null;
  created_at: string;
}
interface AlertListWire {
  items: OutcomeAlert[];
}

export interface LabelCoverage {
  as_of: string;
  definition_version: number;
  good: number;
  bad: number;
  indeterminate: number;
  censored: number;
  mature: number;
  trainable: number;
}

export const opsKeys = {
  alerts: () => ["ops", "alerts"] as const,
  coverage: () => ["ops", "coverage"] as const,
};

export function useAlerts() {
  return useQuery({
    queryKey: opsKeys.alerts(),
    queryFn: () => apiFetch<AlertListWire>("/alerts?limit=100"),
    select: (d) => d.items,
  });
}

export function useLabelCoverage() {
  return useQuery({
    queryKey: opsKeys.coverage(),
    queryFn: () => apiFetch<LabelCoverage>("/labels/coverage"),
  });
}
