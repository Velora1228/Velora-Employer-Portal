"use client";

/* The module's contribution to the overview dashboard. Answers "How many
   organizations are active?" — reuses the list query for a count, adds no
   endpoint or hook, and renders the shared SummaryTile. */

import { SummaryTile } from "@/admin/shared";
import { useCompanies } from "./api";

export function CompaniesSummary() {
  const { data, isLoading, isError } = useCompanies();
  const n = data?.length ?? 0;
  return (
    <SummaryTile
      href="/admin/companies"
      label="Organizations"
      headline={isLoading ? "…" : isError ? "Unavailable" : `${n} active`}
      caption={isError ? "Couldn’t load" : n === 1 ? "company onboarded" : "companies onboarded"}
      tone={isError ? "neutral" : "info"}
    />
  );
}
