import type { Metadata } from "next";
import { CompanyOnboardForm } from "@/admin/companies";
import s from "../companies.module.css";

export const metadata: Metadata = { title: "Onboard a company" };

export default function NewCompanyPage() {
  return (
    <div className={s.page}>
      <header className={s.header}>
        <h1 className={s.title}>Onboard a company</h1>
        <p className={s.lead}>Create a tenant and invite its first administrator.</p>
      </header>
      <CompanyOnboardForm />
    </div>
  );
}
