"use client";

/* Roster data layer — the module owns its query keys and read hooks, built on
   the shared API client and the shared TanStack Query cache. Wire→view mapping
   lives in ./viewmodel; this file is only fetching + caching.

   F1a is READ-ONLY: list (server-side filtered, cursor-paginated) + profile.
   Mutations (create/update/lifecycle/import) arrive in F1b–F1d. */

import { useInfiniteQuery, useQuery, keepPreviousData } from "@tanstack/react-query";
import { apiFetch } from "@/shared";
import type { EmployeeStatus, EmploymentType } from "@/lib/types";
import {
  toRosterEmployee, toRosterProfile,
  type EmployeePageWire, type EmployeeProfileWire, type RosterEmployee, type RosterProfile,
} from "./viewmodel";

const PAGE_SIZE = 25;

export interface RosterFilters {
  q: string;
  status: "all" | EmployeeStatus;
  employmentType: "all" | EmploymentType;
  department: "all" | string;
}

export const rosterKeys = {
  all: ["roster"] as const,
  list: (f: RosterFilters) => ["roster", "list", f] as const,
  profile: (id: string) => ["roster", "profile", id] as const,
};

function toParams(f: RosterFilters, cursor: string | undefined): string {
  const p = new URLSearchParams();
  const q = f.q.trim();
  if (q) p.set("q", q);
  if (f.status !== "all") p.set("status", f.status);
  if (f.employmentType !== "all") p.set("employment_type", f.employmentType);
  if (f.department !== "all") p.set("department", f.department);
  p.set("limit", String(PAGE_SIZE));
  if (cursor) p.set("cursor", cursor);
  return p.toString();
}

/** Paginated employee list. Filters/search are server-side (in the query key);
    pages accumulate via next_cursor and are flattened + mapped in `select`. */
export function useEmployees(filters: RosterFilters) {
  return useInfiniteQuery({
    queryKey: rosterKeys.list(filters),
    queryFn: ({ pageParam }) =>
      apiFetch<EmployeePageWire>(`/employees?${toParams(filters, pageParam)}`),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    // Keep the previous results on screen while a new search/filter query loads.
    // Without this the query goes `pending` on every key change and the whole
    // roster (search box included) is replaced by the loading skeleton, which
    // unmounts the input and drops focus mid-typing.
    placeholderData: keepPreviousData,
    select: (data): { employees: RosterEmployee[] } => ({
      employees: data.pages.flatMap((pg) => pg.items).map(toRosterEmployee),
    }),
  });
}

/** One employee's full profile (obligations, consents, history). `now` is used
    only to derive consent status, so it is passed to the pure mapper. */
export function useEmployeeProfile(id: string | null, now: Date) {
  return useQuery({
    queryKey: rosterKeys.profile(id ?? "none"),
    enabled: id !== null,
    queryFn: () => apiFetch<EmployeeProfileWire>(`/employees/${id}/profile`),
    select: (p): RosterProfile => toRosterProfile(p, now),
  });
}
