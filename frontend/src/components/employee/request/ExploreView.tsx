"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Compass, Lock, Clock, TriangleAlert, RotateCw } from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeRequestContext } from "@/components/employee/hooks";
import {
  AmountControl, TermControl, RepaymentPreview, Warnings,
  termOptions, runSimulation, simWarnings,
} from "./simulator";
import s from "./request.module.css";

export function ExploreView() {
  const { uiState, reload } = useEmployee();
  const { data: ctx } = useEmployeeRequestContext();
  const router = useRouter();

  const elig = ctx.eligibility;
  const options = useMemo(() => termOptions(elig.term_range_months.max), [elig.term_range_months.max]);
  const defaultAmount = Math.min(elig.max_eligible_amount, Math.max(elig.min_amount, 1500));
  const [amount, setAmount] = useState(defaultAmount);
  const [term, setTerm] = useState(options.includes(6) ? 6 : options[0]);

  const sim = useMemo(() => runSimulation(ctx, amount, term), [ctx, amount, term]);
  const warnings = useMemo(() => simWarnings(ctx, sim), [ctx, sim]);

  if (uiState === "error") {
    return (
      <div className={s.page}>
        <EmptyState icon={TriangleAlert} title="We couldn’t load this right now"
          description="Your data is safe — this is a display error. Please try again."
          action={<Button variant="secondary" icon={RotateCw} onClick={reload}>Try again</Button>} />
      </div>
    );
  }
  if (uiState === "loading") {
    return (
      <div className={s.page} aria-busy="true">
        <div className={s.intro}><Skeleton width="16rem" height="1.4rem" /><Skeleton width="30rem" height="1rem" /></div>
        <div className={s.split}>
          <Skeleton width="100%" height="16rem" radius="var(--radius-xl)" />
          <Skeleton width="100%" height="20rem" radius="var(--radius-xl)" />
        </div>
      </div>
    );
  }

  // Gates — exploring is only meaningful when a request is possible.
  if (elig.has_active_advance) {
    return (
      <div className={s.page}>
        <Intro />
        <EmptyState icon={Lock} title="You already have an active advance"
          description="Most people have one advance at a time. You’ll be able to explore and request another once this one’s fully repaid."
          action={<Button variant="secondary" onClick={() => router.push("/employee/advances")}>View my advance</Button>} />
      </div>
    );
  }
  if (!elig.is_eligible) {
    return (
      <div className={s.page}>
        <Intro />
        <EmptyState icon={Clock} title="Not available just yet"
          description={elig.blockers[0] ?? "You’re not eligible for an advance right now."}
          action={<Button variant="secondary" onClick={() => router.push("/employee/eligibility")}>See your eligibility</Button>} />
      </div>
    );
  }

  return (
    <div className={s.page}>
      <Intro />
      <div className={s.split}>
        <div>
          <AmountControl value={amount} min={elig.min_amount} max={elig.max_eligible_amount} onChange={setAmount} />
          <TermControl value={term} options={options} perDeductionFor={(t) => runSimulation(ctx, amount, t).perDeduction} onChange={setTerm} />
          {warnings.length > 0 && <div style={{ marginTop: "var(--space-xl)" }}><Warnings items={warnings} /></div>}
        </div>

        <div className={s.previewPane}>
          <Widget title="What this would mean" icon={Compass}>
            <RepaymentPreview ctx={ctx} sim={sim} />
          </Widget>
        </div>
      </div>

      <Widget title="" icon={Compass} labelledBy="explore-cta">
        <div className={s.exploreCta}>
          <span className={s.exploreCtaText} id="explore-cta">
            Happy with this? Starting a request just sends it to your HR team — nothing’s agreed until you accept a final offer.
          </span>
          <Button variant="primary" onClick={() => router.push(`/employee/request?amount=${amount}&term=${term}`)}>
            Start a request
          </Button>
        </div>
      </Widget>
    </div>
  );
}

function Intro() {
  return (
    <div className={s.intro}>
      <h2 className={s.introTitle}>Explore an advance</h2>
      <p className={s.introSub}>
        See exactly what an advance would mean for your pay. Move the slider and try different repayment periods —
        nothing here is a request, and nothing affects your pay.
      </p>
    </div>
  );
}
