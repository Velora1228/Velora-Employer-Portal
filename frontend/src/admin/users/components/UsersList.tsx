"use client";

import { useState } from "react";
import { useAuth, useToast } from "@/admin/shared";
import { useUsers, useSetUserActive } from "../api";
import s from "./UsersList.module.css";

export function UsersList() {
  const { user: me } = useAuth();
  const { notify } = useToast();
  const { data, isLoading, isError, refetch } = useUsers();
  const setActive = useSetUserActive();
  // Which row is mid-confirm for the destructive deactivate (inline, no modal).
  const [confirmingId, setConfirmingId] = useState<string | null>(null);

  if (isLoading) return <p className={s.state}>Loading users…</p>;
  if (isError) {
    return (
      <p className={s.error} role="alert">
        Couldn’t load users.{" "}
        <button className={s.retry} onClick={() => refetch()}>Try again</button>
      </p>
    );
  }

  const users = data ?? [];
  if (users.length === 0) return <p className={s.state}>No users yet.</p>;

  const toggle = (id: string, active: boolean) => {
    setConfirmingId(null);
    setActive.mutate(
      { id, active },
      {
        onSuccess: () => notify(active ? "User reactivated." : "User deactivated.", "success"),
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  return (
    <table className={s.table}>
      <thead>
        <tr>
          <th className={s.th}>Email</th>
          <th className={s.th}>Role</th>
          <th className={s.th}>Status</th>
          <th className={s.th}>Actions</th>
        </tr>
      </thead>
      <tbody>
        {users.map((u) => (
          <tr key={u.id} className={s.row}>
            <td className={s.td}>{u.email}</td>
            <td className={`${s.td} ${s.role}`}>{u.role.replace(/_/g, " ")}</td>
            <td className={s.td}>
              <span className={s.status} data-active={u.is_active}>
                {u.is_active ? "Active" : "Inactive"}
              </span>
            </td>
            <td className={`${s.td} ${s.actions}`}>
              {u.id === me?.id ? (
                <span className={s.selfNote}>—</span>
              ) : !u.is_active ? (
                <button
                  className={s.action}
                  onClick={() => toggle(u.id, true)}
                  disabled={setActive.isPending}
                >
                  Reactivate
                </button>
              ) : confirmingId === u.id ? (
                <span className={s.confirm}>
                  Deactivate?{" "}
                  <button
                    className={`${s.action} ${s.danger}`}
                    onClick={() => toggle(u.id, false)}
                    disabled={setActive.isPending}
                  >
                    Confirm
                  </button>
                  <button className={s.action} onClick={() => setConfirmingId(null)}>
                    Cancel
                  </button>
                </span>
              ) : (
                <button
                  className={s.action}
                  onClick={() => setConfirmingId(u.id)}
                  disabled={setActive.isPending}
                >
                  Deactivate
                </button>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
