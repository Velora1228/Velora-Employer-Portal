"use client";

import { useCompanies } from "../api";
import s from "./CompaniesList.module.css";

export function CompaniesList() {
  const { data, isLoading, isError, refetch } = useCompanies();

  if (isLoading) return <p className={s.state}>Loading companies…</p>;
  if (isError) {
    return (
      <p className={s.error} role="alert">
        Couldn’t load companies.{" "}
        <button className={s.retry} onClick={() => refetch()}>Try again</button>
      </p>
    );
  }

  const companies = data ?? [];
  if (companies.length === 0) {
    return <p className={s.state}>No companies onboarded yet.</p>;
  }

  return (
    <table className={s.table}>
      <thead>
        <tr>
          <th className={s.th}>Name</th>
          <th className={s.th}>Industry</th>
          <th className={s.th}>Onboarded</th>
        </tr>
      </thead>
      <tbody>
        {companies.map((c) => (
          <tr key={c.id} className={s.row}>
            <td className={s.td}>{c.name}</td>
            <td className={s.td}>{c.industry ?? "—"}</td>
            <td className={s.td}>
              {new Date(c.created_at).toLocaleDateString(undefined, {
                year: "numeric",
                month: "short",
                day: "numeric",
              })}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
