"use client";

/* The module's contribution to the operational home. It is imported statically
   from the barrel by the home page — the first exercise of the composition
   seam (Architecture §9). Deliberately minimal: it reuses the list query for a
   count, adds no new endpoint or hook. */

import Link from "next/link";
import { useCompanies } from "./api";
import s from "./CompaniesSummary.module.css";

export function CompaniesSummary() {
  const { data, isLoading, isError } = useCompanies();
  const count = data?.length ?? 0;

  return (
    <Link href="/admin/companies" className={s.tile}>
      <span className={s.head}>Companies</span>
      <span className={s.value}>
        {isLoading ? "…" : isError ? "—" : count}
      </span>
      <span className={s.sub}>
        {isError ? "Couldn’t load" : "onboarded — view all"}
      </span>
    </Link>
  );
}
