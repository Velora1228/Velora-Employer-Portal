import type { Metadata } from "next";
import Link from "next/link";
import { PageHeader } from "@/admin/shared";
import { CompaniesList } from "@/admin/companies";
import s from "./companies.module.css";

export const metadata: Metadata = { title: "Companies" };

export default function CompaniesPage() {
  return (
    <div className={s.page}>
      <div className={s.topbar}>
        <PageHeader title="Companies" lead="Client companies on the Velora platform." />
        <Link href="/admin/companies/new" className={s.newBtn}>New company</Link>
      </div>
      <CompaniesList />
    </div>
  );
}
