import type { Metadata } from "next";
import { PageHeader } from "@/admin/shared";
import { OperationsStatus } from "@/admin/operations";
import s from "./operations.module.css";

export const metadata: Metadata = { title: "Operations" };

export default function OperationsPage() {
  return (
    <div className={s.page}>
      <PageHeader
        title="Operations"
        lead="Platform health at a glance — monitoring, label pipeline, and open alerts."
      />
      <OperationsStatus />
    </div>
  );
}
