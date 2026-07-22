"use client";

/* Users data layer — the module owns its keys, query, and mutations, built on
   the shared API client and exposed only through the barrel. No wire→view
   mapping: the list renders the API's fields as-is (same as companies). */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/admin/shared";

/** The subset of the backend UserRead the list consumes; other wire fields are
    ignored until a surface needs them. `role` is the backend UserRole value
    (e.g. "company_admin"). */
export interface User {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
}

/* Now earned: the list query reads this key and the mutation invalidates it —
   two consumers. */
export const userKeys = {
  list: () => ["users", "list"] as const,
};

export function useUsers() {
  return useQuery({
    queryKey: userKeys.list(),
    queryFn: () => apiFetch<User[]>("/users"),
  });
}

/* Toggle a user's access. Deactivate uses the dedicated endpoint (it emits a
   specific `user_deactivated` audit event and revokes sessions); reactivate
   uses PATCH (no dedicated reactivate endpoint exists). Both revoke/restore via
   the backend — the frontend just refreshes the list on settle. */
export function useSetUserActive() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, active }: { id: string; active: boolean }) => {
      if (active) {
        await apiFetch<unknown>(`/users/${id}`, {
          method: "PATCH",
          body: { is_active: true },
        });
      } else {
        await apiFetch<unknown>(`/users/${id}/deactivate`, { method: "POST" });
      }
    },
    onSettled: () => qc.invalidateQueries({ queryKey: userKeys.list() }),
  });
}

/* Force a password reset. The backend runs one flow regardless of whether the
   user was never activated or already active (it revokes sessions and issues a
   set-password link), so the frontend exposes a single neutral action. */
export function useResetUserPassword() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<unknown>(`/users/${id}/reset-password`, { method: "POST" }),
    onSettled: () => qc.invalidateQueries({ queryKey: userKeys.list() }),
  });
}
