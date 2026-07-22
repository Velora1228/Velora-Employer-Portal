import type { Metadata } from "next";
import { PageHeader } from "@/admin/shared";
import { CompanyOnboardForm } from "@/admin/companies";
import s from "../companies.module.css";

export const metadata: Metadata = { title: "Onboard a company" };

export default function NewCompanyPage() {
  return (
    <div className={s.page}>
      <PageHeader
        title="Onboard a company"
        lead="Create a tenant and invite its first administrator."
      />
      <CompanyOnboardForm />
    </div>
  );
}
