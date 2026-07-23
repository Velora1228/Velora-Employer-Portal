"use client";

/* Overview-dashboard summary for the users module. Answers "Who is using the
   platform?" — reuses the users list query (no new endpoint/hook) and renders
   the shared SummaryTile: how many people, how many active. */

import { SummaryTile } from "@/admin/shared";
import { useUsers } from "./api";

export function UsersSummary() {
  const { data, isLoading, isError } = useUsers();
  const users = data ?? [];
  const total = users.length;
  const active = users.filter((u) => u.is_active).length;
  return (
    <SummaryTile
      href="/admin/users"
      label="Users"
      headline={isLoading ? "…" : isError ? "Unavailable" : `${total} ${total === 1 ? "user" : "users"}`}
      caption={isError ? "Couldn’t load" : `${active} active`}
      tone={isError ? "neutral" : "info"}
    />
  );
}
