import type { Metadata } from "next";
import Link from "next/link";
import { CompaniesList } from "@/admin/companies";
import s from "./companies.module.css";

export const metadata: Metadata = { title: "Companies" };

export default function CompaniesPage() {
  return (
    <div className={s.page}>
      <div className={s.topbar}>
        <header className={s.header}>
          <h1 className={s.title}>Companies</h1>
          <p className={s.lead}>Client companies on the Velora platform.</p>
        </header>
        <Link href="/admin/companies/new" className={s.newBtn}>New company</Link>
      </div>
      <CompaniesList />
    </div>
  );
}
