import { Suspense } from "react";
import { RequestWizard } from "@/components/employee/request/RequestWizard";

export default function RequestPage() {
  // RequestWizard reads useSearchParams (?amount, ?term, ?review) — Suspense-wrapped per Next requirements.
  return (
    <Suspense fallback={null}>
      <RequestWizard />
    </Suspense>
  );
}
