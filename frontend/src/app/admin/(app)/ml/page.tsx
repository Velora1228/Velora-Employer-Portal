import type { Metadata } from "next";
import { PageHeader } from "@/admin/shared";
import { ModelRegistry } from "@/admin/ml";
import s from "./ml.module.css";

export const metadata: Metadata = { title: "ML Platform" };

export default function MlPage() {
  return (
    <div className={s.page}>
      <PageHeader
        title="Model registry"
        lead="Scoring model versions on the Velora platform — status, kind, and metrics."
      />
      <ModelRegistry />
    </div>
  );
}
