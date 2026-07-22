"use client";

import { useUsers } from "../api";
import s from "./UsersList.module.css";

export function UsersList() {
  const { data, isLoading, isError, refetch } = useUsers();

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

  return (
    <table className={s.table}>
      <thead>
        <tr>
          <th className={s.th}>Email</th>
          <th className={s.th}>Role</th>
          <th className={s.th}>Status</th>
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
              {u.must_reset_password && <span className={s.reset}>Reset required</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
