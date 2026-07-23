"use client";

import { useState } from "react";
import { useAuth } from "@/shared";
import { useToast } from "@/admin/shared";
import {
  useUsers, useSetUserActive, useResetUserPassword, useAssignableRoles, useChangeRole,
} from "../api";
import s from "./UsersList.module.css";

type Confirm = { id: string; action: "deactivate" | "reset" | "role" } | null;

export function UsersList() {
  const { user: me } = useAuth();
  const { notify } = useToast();
  const { data, isLoading, isError, refetch } = useUsers();
  const roles = useAssignableRoles();
  const setActive = useSetUserActive();
  const resetPassword = useResetUserPassword();
  const changeRole = useChangeRole();
  // Which row+action is mid-confirm (inline, no modal).
  const [confirming, setConfirming] = useState<Confirm>(null);
  const [roleChoice, setRoleChoice] = useState<string>("");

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

  const busy = setActive.isPending || resetPassword.isPending || changeRole.isPending;
  // Roles this actor may assign within a tenant (super-boundary excluded here).
  const assignableTenantRoles = (roles.data ?? []).filter((r) => r.assignable && r.scope === "tenant");
  const canChangeRoles = assignableTenantRoles.length > 0;
  // The role COLUMN uses the same canonical labels as the picker — both come
  // from the /users/roles catalog (derived from the backend RoleDefinition),
  // so wording is identical everywhere. Falls back to the raw value only while
  // the catalog is loading.
  const roleLabel = (value: string) =>
    (roles.data ?? []).find((r) => r.value === value)?.label ?? value.replace(/_/g, " ");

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

  const saveRole = (id: string, role: string, label: string) => {
    setConfirming(null);
    changeRole.mutate(
      { id, role },
      {
        onSuccess: () => notify(`Role changed to ${label}. Their sessions were ended.`, "success"),
        onError: (err) => notify(err.message, "error"),
      },
    );
  };

  const startRole = (currentRole: string) => (id: string) => {
    setRoleChoice(currentRole);
    setConfirming({ id, action: "role" });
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
        {users.map((u) => {
          const isSelf = u.id === me?.id;
          const isSuper = u.role === "super_admin";
          const rowConfirm = confirming?.id === u.id ? confirming : null;
          return (
            <tr key={u.id} className={s.row}>
              <td className={s.td}>{u.email}</td>
              <td className={`${s.td} ${s.role}`}>{roleLabel(u.role)}</td>
              <td className={s.td}>
                <span className={s.status} data-active={u.is_active}>
                  {u.is_active ? "Active" : "Inactive"}
                </span>
              </td>
              <td className={`${s.td} ${s.actions}`}>
                {isSelf ? (
                  <span className={s.selfNote}>—</span>
                ) : !u.is_active ? (
                  <button className={s.action} onClick={() => toggle(u.id, true)} disabled={busy}>
                    Reactivate
                  </button>
                ) : rowConfirm?.action === "role" ? (
                  <span className={s.confirm}>
                    <label className={s.srOnly} htmlFor={`role-${u.id}`}>New role for {u.email}</label>
                    <select
                      id={`role-${u.id}`}
                      className={s.roleSelect}
                      value={roleChoice}
                      onChange={(e) => setRoleChoice(e.target.value)}
                    >
                      {assignableTenantRoles.map((r) => (
                        <option key={r.value} value={r.value}>{r.label}</option>
                      ))}
                    </select>
                    <button
                      className={`${s.action} ${s.danger}`}
                      disabled={busy || roleChoice === u.role}
                      onClick={() =>
                        saveRole(
                          u.id, roleChoice,
                          assignableTenantRoles.find((r) => r.value === roleChoice)?.label ?? roleChoice,
                        )
                      }
                    >
                      Save
                    </button>
                    <button className={s.action} onClick={() => setConfirming(null)}>Cancel</button>
                  </span>
                ) : rowConfirm ? (
                  <span className={s.confirm}>
                    {rowConfirm.action === "deactivate" ? "Deactivate?" : "Reset this user’s password?"}{" "}
                    <button
                      className={`${s.action} ${s.danger}`}
                      onClick={() =>
                        rowConfirm.action === "deactivate" ? toggle(u.id, false) : reset(u.id)
                      }
                      disabled={busy}
                    >
                      Confirm
                    </button>
                    <button className={s.action} onClick={() => setConfirming(null)}>Cancel</button>
                  </span>
                ) : (
                  <>
                    {canChangeRoles && !isSuper && (
                      <button
                        className={s.action}
                        onClick={() => startRole(u.role)(u.id)}
                        disabled={busy}
                      >
                        Change role
                      </button>
                    )}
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
          );
        })}
      </tbody>
    </table>
  );
}
