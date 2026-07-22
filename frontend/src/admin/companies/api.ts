"use client";

/* Companies data layer — the module owns its query keys and hooks, built on the
   shared API client, and exposes them only through the barrel. This is the
   template every feature module follows. Only the one key/hook actually used is
   defined (no speculative detail()/mutation keys yet). */

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/admin/shared";
import { type Company, type CompanyRaw, toCompany } from "./types";

export const companyKeys = {
  list: () => ["companies", "list"] as const,
};

export function useCompanies() {
  return useQuery({
    queryKey: companyKeys.list(),
    queryFn: async (): Promise<Company[]> => {
      const raw = await apiFetch<CompanyRaw[]>("/companies");
      return raw.map(toCompany);
    },
  });
}
