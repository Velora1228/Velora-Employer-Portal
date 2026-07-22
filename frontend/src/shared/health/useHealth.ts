"use client";

/* System-health is an APPLICATION-level concern (not owned by any feature
   module), so its hook lives in `shared/`. It backs the operational home's
   "System" tile. Two probes: API liveness and DB readiness. */

import { useQuery } from "@tanstack/react-query";
import { apiFetch, ApiError } from "../api/client";

export interface HealthState {
  api: "ok" | "down";
  db: "ok" | "down" | "unknown";
}

async function probe(): Promise<HealthState> {
  let api: HealthState["api"] = "down";
  let db: HealthState["db"] = "unknown";
  try {
    await apiFetch<{ status: string }>("/health", { anonymous: true });
    api = "ok";
  } catch {
    return { api: "down", db: "unknown" };
  }
  try {
    await apiFetch<{ status: string }>("/health/db", { anonymous: true });
    db = "ok";
  } catch (e) {
    // A reachable API with an explicit failure means the DB probe ran and failed.
    db = e instanceof ApiError ? "down" : "unknown";
  }
  return { api, db };
}

export function useHealth() {
  return useQuery({
    queryKey: ["shared", "health"],
    queryFn: () => probe(),
    refetchInterval: 60_000,
    staleTime: 30_000,
  });
}
