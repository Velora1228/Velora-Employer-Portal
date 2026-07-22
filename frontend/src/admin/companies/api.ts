"use client";

/* Companies data layer — the module owns its query key(s) and hook, built on
   the shared API client and exposed only through the barrel. The Company shape
   is small enough to live here directly. There is deliberately NO wire→view
   mapping: the list renders the API's fields as-is, so a mapping layer would be
   ceremony. Introduce a view model only when a surface needs a real transform
   (multiple renames, computed fields, or redaction). */

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/admin/shared";

/** The subset of the backend CompanyRead the admin UI consumes; extra wire
    fields are ignored. */
export interface Company {
  id: string;
  name: string;
  industry: string | null;
  created_at: string;
}

export const companyKeys = {
  list: () => ["companies", "list"] as const,
};

export function useCompanies() {
  return useQuery({
    queryKey: companyKeys.list(),
    queryFn: () => apiFetch<Company[]>("/companies"),
  });
}
