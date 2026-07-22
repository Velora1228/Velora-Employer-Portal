"use client";

/* Companies data layer — the module owns its query key(s) and hooks, built on
   the shared API client and exposed only through the barrel. No wire→view
   mapping: the UI renders the API's fields as-is. */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, ApiError } from "@/admin/shared";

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

/* Onboarding is two sequential backend calls: create the tenant, then invite
   its first admin (company_admin) — the backend issues the invite server-side.
   They must be sequential because POST /users needs the new company's id.

   Partial failure is reported honestly, not rolled back: once POST /companies
   commits, the company exists. If the invite then fails we throw a message that
   says so; onSettled still refreshes the list because the company is real. */
export function useCreateCompany() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ name, email }: { name: string; email: string }) => {
      const company = await apiFetch<{ id: string; name: string }>("/companies", {
        method: "POST",
        body: { name },
      });
      try {
        await apiFetch<unknown>("/users", {
          method: "POST",
          body: { email, role: "company_admin", company_id: company.id },
        });
      } catch (err) {
        // Preserve the real backend reason (e.g. "a user with that email
        // already exists") instead of masking it — the company is committed,
        // so honest reporting lets the operator act correctly.
        const reason = err instanceof ApiError ? err.message : "an unexpected error occurred";
        throw new Error(
          `“${name}” was created, but adding its admin failed: ${reason}. You can invite them later.`,
        );
      }
      return company;
    },
    onSettled: () => qc.invalidateQueries({ queryKey: companyKeys.list() }),
  });
}
