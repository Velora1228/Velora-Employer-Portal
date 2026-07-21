"use client";

import { Check } from "lucide-react";
import { shortDate } from "@/lib/format";
import { LOCALE } from "@/lib/employee/fixtures";
import type { RequestTimelineStep } from "@/lib/employee/types";
import s from "./request.module.css";

export function RequestTimeline({ steps }: { steps: RequestTimelineStep[] }) {
  return (
    <div className={s.rtl}>
      {steps.map((step, i) => (
        <div key={step.id} className={s.rtlItem}>
          <span className={s.rtlRail} aria-hidden>
            <span className={s.rtlDot} data-state={step.state}>
              {step.state === "done" ? <Check /> : null}
            </span>
            {i < steps.length - 1 && <span className={s.rtlLine} />}
          </span>
          <span className={s.rtlBody}>
            <span className={s.rtlLabel} data-state={step.state}>{step.label}</span>
            <span className={s.rtlDetail}>
              {step.detail ?? (step.at ? shortDate(step.at, LOCALE) : "")}
            </span>
          </span>
        </div>
      ))}
    </div>
  );
}
