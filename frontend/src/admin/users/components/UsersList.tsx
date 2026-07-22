"use client";

import { useState } from "react";
import { useAuth } from "@/shared";
import { useToast } from "@/admin/shared";
import { useUsers, useSetUserActive, useResetUserPassword } from "../api";
import s from "./UsersList.module.css";

type Confirm = { id: string; action: "deactivate" | "reset" } | null;

export function UsersList() {
  const { user: me } = useAuth();
  const { notify } = useToast();
  const { data, isLoading, isError, refetch } = useUsers();
  const setActive = useSetUserActive();
  const resetPassword = useResetUserPassword();
  // Which row+action is mid-confirm (inline, no modal).
  const [confirming, setConfirming] = useState<Confirm>(null);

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

  const busy = setActive.isPending || resetPassword.isPending;

  const toggle = (id: string, active: boolean) => {
    setConfirming(null);
    setActive.mutate(
      { id, active },
      {
        onSuccess: () => notify(active ? "User reactivated." : "User deactivated.", "success"),
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  const reset = (id: string) => {
    setConfirming(null);
    resetPassword.mutate(id, {
      onSuccess: () => notify("Password reset — the user must set a new password.", "success"),
      onError: (err) => notify(err.message, "error"),
    });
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
                <button className={s.action} onClick={() => toggle(u.id, true)} disabled={busy}>
                  Reactivate
                </button>
              ) : confirming?.id === u.id ? (
                <span className={s.confirm}>
                  {confirming.action === "deactivate" ? "Deactivate?" : "Reset this user’s password?"}{" "}
                  <button
                    className={`${s.action} ${s.danger}`}
                    onClick={() =>
                      confirming.action === "deactivate" ? toggle(u.id, false) : reset(u.id)
                    }
                    disabled={busy}
                  >
                    Confirm
                  </button>
                  <button className={s.action} onClick={() => setConfirming(null)}>
                    Cancel
                  </button>
                </span>
              ) : (
                <>
                  <button
                    className={s.action}
                    onClick={() => setConfirming({ id: u.id, action: "deactivate" })}
                    disabled={busy}
                  >
                    Deactivate
                  </button>
                  <button
                    className={s.action}
                    onClick={() => setConfirming({ id: u.id, action: "reset" })}
                    disabled={busy}
                  >
                    Reset password
                  </button>
                </>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
