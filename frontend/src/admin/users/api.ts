"use client";

/* Users data layer — the module owns its hook, built on the shared API client
   and exposed only through the barrel. No wire→view mapping: the list renders
   the API's fields as-is (same as companies). The query key is inlined — there
   is one consumer and nothing invalidates it yet; a userKeys factory is earned
   only when a mutation needs to invalidate this list. */

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/admin/shared";

/** The subset of the backend UserRead the list consumes; extra wire fields
    (company_id, mfa_enabled, created_at, …) are ignored until a surface needs
    them. `role` is the backend UserRole value (e.g. "company_admin"). */
export interface User {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  must_reset_password: boolean;
}

export function useUsers() {
  return useQuery({
    queryKey: ["users", "list"],
    queryFn: () => apiFetch<User[]>("/users"),
  });
}
