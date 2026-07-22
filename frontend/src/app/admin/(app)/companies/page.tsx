import type { Metadata } from "next";
import { CompaniesList } from "@/admin/companies";
import s from "./companies.module.css";

export const metadata: Metadata = { title: "Companies" };

export default function CompaniesPage() {
  return (
    <div className={s.page}>
      <header className={s.header}>
        <h1 className={s.title}>Companies</h1>
        <p className={s.lead}>Client companies on the Velora platform.</p>
      </header>
      <CompaniesList />
    </div>
  );
}
