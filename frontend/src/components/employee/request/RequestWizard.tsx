"use client";

import { useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Compass, Lock, Clock, FileSignature, CircleCheck, TriangleAlert, RotateCw, ArrowLeft, ArrowRight,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { currency, dayMonth } from "@/lib/format";
import { CURRENCY, LOCALE } from "@/lib/employee/fixtures";
import { EMP_REQUEST_STATUS_META } from "@/lib/employee/labels";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeRequestContext } from "@/components/employee/hooks";
import type { RequestContext, RequestTimelineStep } from "@/lib/employee/types";
import {
  AmountControl, TermControl, RepaymentPreview, Warnings,
  termOptions, runSimulation, simWarnings,
} from "./simulator";
import { RequestTimeline } from "./RequestTimeline";
import { OfferReview } from "./OfferReview";
import s from "./request.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

/* ---- Entry: gates then the flow ----------------------------------------- */

export function RequestWizard() {
  const { uiState, reload } = useEmployee();
  const { data: ctx } = useEmployeeRequestContext();
  const router = useRouter();
  const params = useSearchParams();
  const reviewId = params.get("review");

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
        <Skeleton width="20rem" height="1.4rem" />
        <Skeleton width="100%" height="26rem" radius="var(--radius-xl)" />
      </div>
    );
  }

  const { eligibility: elig, openRequest } = ctx;

  // Reviewing a modified offer.
  if (reviewId && openRequest && openRequest.request_id === reviewId && openRequest.offer) {
    return <OfferReview ctx={ctx} request={openRequest} />;
  }

  // A request is already in progress — you can't start a second.
  if (openRequest) {
    const meta = EMP_REQUEST_STATUS_META[openRequest.status];
    const isOffer = openRequest.status === "offer_modified";
    return (
      <div className={s.page}>
        <EmptyState
          icon={FileSignature}
          title="You already have a request in progress"
          description={`Your request for ${fmt(openRequest.requested_amount)} is ${meta.label.toLowerCase()}. You can start a new one once this is resolved.`}
          action={
            <Button variant={isOffer ? "primary" : "secondary"} onClick={() => router.push(isOffer ? `/employee/request?review=${openRequest.request_id}` : "/employee/advances")}>
              {isOffer ? "Review the offer" : "View details"}
            </Button>
          }
        />
      </div>
    );
  }

  if (elig.has_active_advance) {
    return (
      <div className={s.page}>
        <EmptyState icon={Lock} title="You already have an active advance"
          description="Most people have one advance at a time. You’ll be able to request another once this one’s fully repaid."
          action={<Button variant="secondary" onClick={() => router.push("/employee/advances")}>View my advance</Button>} />
      </div>
    );
  }
  if (!elig.is_eligible) {
    return (
      <div className={s.page}>
        <EmptyState icon={Clock} title="Not available just yet"
          description={elig.blockers[0] ?? "You’re not eligible for an advance right now."}
          action={<Button variant="secondary" onClick={() => router.push("/employee/eligibility")}>See your eligibility</Button>} />
      </div>
    );
  }

  return <WizardFlow ctx={ctx} initialAmount={Number(params.get("amount"))} initialTerm={Number(params.get("term"))} />;
}

/* ---- The 4-step flow ---------------------------------------------------- */

const STEP_NAMES = ["Amount", "Period", "Reason", "Review"];

function WizardFlow({ ctx, initialAmount, initialTerm }: { ctx: RequestContext; initialAmount: number; initialTerm: number }) {
  const router = useRouter();
  const { now } = useEmployee();
  const elig = ctx.eligibility;
  const options = useMemo(() => termOptions(elig.term_range_months.max), [elig.term_range_months.max]);
  const clampAmt = (v: number) => Math.min(elig.max_eligible_amount, Math.max(elig.min_amount, Math.round(v / 50) * 50));

  const [step, setStep] = useState(1);
  const [amount, setAmount] = useState(
    Number.isFinite(initialAmount) && initialAmount > 0 ? clampAmt(initialAmount) : clampAmt(Math.max(elig.min_amount, 1500)),
  );
  const [term, setTerm] = useState(options.includes(initialTerm) ? initialTerm : (options.includes(6) ? 6 : options[0]));
  const [reasonId, setReasonId] = useState<string | null>(null);
  const [reasonTouched, setReasonTouched] = useState(false);
  const [description, setDescription] = useState("");
  const [consents, setConsents] = useState<Record<string, boolean>>(
    () => Object.fromEntries(ctx.required_consents.map((c) => [c.type, c.status === "granted"])),
  );
  const [outcome, setOutcome] = useState<"editing" | "submitted" | "withdrawn">("editing");

  const sim = useMemo(() => runSimulation(ctx, amount, term), [ctx, amount, term]);
  const warnings = useMemo(() => simWarnings(ctx, sim), [ctx, sim]);
  const allConsented = ctx.required_consents.every((c) => consents[c.type]);
  const reasonLabel = ctx.reasons.find((r) => r.id === reasonId)?.label ?? "";

  /* ---- Submitted / withdrawn -------------------------------------------- */
  if (outcome !== "editing") {
    const withdrawn = outcome === "withdrawn";
    const timeline: RequestTimelineStep[] = withdrawn
      ? [{ id: "submitted", label: "Request sent", detail: null, at: now.toISOString(), state: "done" },
         { id: "withdrawn", label: "You withdrew this request", detail: null, at: now.toISOString(), state: "done" }]
      : [{ id: "submitted", label: "Request sent", detail: null, at: now.toISOString(), state: "done" },
         { id: "review", label: "Your HR team reviews", detail: "Usually within a couple of working days", at: null, state: "current" },
         { id: "decision", label: "Decision", detail: "They’ll approve it or suggest terms", at: null, state: "upcoming" },
         { id: "disbursed", label: "Money on its way", detail: null, at: null, state: "upcoming" }];

    return (
      <div className={s.page}>
        <div className={s.success}>
          <span className={s.successIcon} style={withdrawn ? { background: "var(--surface-3)", color: "var(--muted)" } : undefined}>
            {withdrawn ? <RotateCw aria-hidden /> : <CircleCheck aria-hidden />}
          </span>
          <div>
            <p className={s.successTitle}>{withdrawn ? "Request withdrawn" : "Request sent"}</p>
            <p className={s.successText}>
              {withdrawn
                ? "No problem at all — nothing was shared with anyone. You can start a fresh request whenever you’re ready."
                : `Your request for ${fmt(amount)} over ${term} months is with your HR team. We’ll let you know as soon as there’s an update — usually within a couple of working days. Nothing’s agreed and no money moves until you accept a final offer.`}
            </p>
          </div>
          <div className={s.offerActions} style={{ justifyContent: "center" }}>
            <Button variant="primary" onClick={() => router.push("/employee")}>Back to dashboard</Button>
            {!withdrawn && <Button variant="ghost" onClick={() => setOutcome("withdrawn")}>Withdraw request</Button>}
          </div>
        </div>
        <div style={{ maxWidth: "34rem", marginInline: "auto", width: "100%" }}>
          <Widget title="What happens next" icon={FileSignature}>
            <RequestTimeline steps={timeline} />
          </Widget>
        </div>
        <p className={s.previewNote}>Preview — your request updates this screen but isn’t saved to a live system yet.</p>
      </div>
    );
  }

  /* ---- Editing steps ---------------------------------------------------- */
  const canContinue = step !== 3 || reasonId !== null;

  const Stepper = (
    <div className={s.stepper} aria-label={`Step ${step} of 4`}>
      {STEP_NAMES.map((name, i) => {
        const n = i + 1;
        const state = n < step ? "done" : n === step ? "current" : "upcoming";
        return (
          <div key={name} className={s.stepItem}>
            <span className={s.stepDot} data-state={state} aria-hidden>{state === "done" ? "✓" : n}</span>
            <span className={`${s.stepName} ${s.stepNameHide}`} data-state={state}>{name}</span>
            {n < 4 && <span className={s.stepConn} aria-hidden />}
          </div>
        );
      })}
    </div>
  );

  const previewPane = (
    <div className={s.previewPane}>
      <Widget title="What this would mean" icon={Compass}>
        <RepaymentPreview ctx={ctx} sim={sim} showSchedule={step >= 2} />
      </Widget>
    </div>
  );

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Request an advance</h2>
        <p className={s.introSub}>A few quick steps. You’ll see exactly what you’d repay before anything is sent.</p>
      </div>
      {Stepper}

      {step === 1 && (
        <div className={s.split}>
          <div><AmountControl value={amount} min={elig.min_amount} max={elig.max_eligible_amount} onChange={setAmount} /></div>
          {previewPane}
        </div>
      )}

      {step === 2 && (
        <div className={s.split}>
          <div><TermControl value={term} options={options} perDeductionFor={(t) => runSimulation(ctx, amount, t).perDeduction} onChange={setTerm} /></div>
          {previewPane}
        </div>
      )}

      {step === 3 && (
        <div className={s.split}>
          <div>
            <div className={s.field}>
              <span className={s.fieldLabel}>What’s it for?</span>
              <span className={s.fieldHint}>This helps your HR team understand your request. There are no wrong answers.</span>
              <div className={s.reasonGrid} role="group" aria-label="Reason">
                {ctx.reasons.map((r) => (
                  <button key={r.id} type="button" className={s.reasonBtn} aria-pressed={reasonId === r.id}
                    onClick={() => { setReasonId(r.id); setReasonTouched(true); }}>
                    {r.label}
                  </button>
                ))}
              </div>
              {reasonTouched && !reasonId && <span className={s.fieldHint} style={{ color: "var(--critical-fg)" }}>Please choose a reason to continue.</span>}
            </div>
            <div className={s.field}>
              <label className={s.fieldLabel} htmlFor="desc">Anything you’d like to add? <span className={s.fieldHint}>(optional)</span></label>
              <textarea id="desc" className={s.textarea} value={description} maxLength={500}
                placeholder="A short note for your HR team, if it helps."
                onChange={(e) => setDescription(e.target.value)} />
            </div>
          </div>
          {previewPane}
        </div>
      )}

      {step === 4 && (
        <ReviewStep
          ctx={ctx} amount={amount} term={term} sim={sim} reasonLabel={reasonLabel} description={description}
          warnings={warnings} consents={consents}
          onToggleConsent={(t) => setConsents((c) => ({ ...c, [t]: !c[t] }))}
        />
      )}

      <div className={s.wizNav}>
        {step > 1
          ? <Button variant="ghost" icon={ArrowLeft} onClick={() => setStep((n) => n - 1)}>Back</Button>
          : <Button variant="ghost" onClick={() => router.push("/employee/explore")}>Cancel</Button>}
        {step < 4
          ? <Button variant="primary" icon={ArrowRight} disabled={!canContinue} onClick={() => { if (step === 3) setReasonTouched(true); if (canContinue) setStep((n) => n + 1); }}>Continue</Button>
          : <Button variant="primary" disabled={!allConsented} onClick={() => setOutcome("submitted")}>Send request</Button>}
      </div>
    </div>
  );
}

/* ---- Step 4 review ------------------------------------------------------- */

function ReviewStep({
  ctx, amount, term, sim, reasonLabel, description, warnings, consents, onToggleConsent,
}: {
  ctx: RequestContext; amount: number; term: number; sim: ReturnType<typeof runSimulation>;
  reasonLabel: string; description: string; warnings: { tone: "caution" | "info"; text: string }[];
  consents: Record<string, boolean>; onToggleConsent: (t: string) => void;
}) {
  const ob = ctx.eligibility.existing_obligations;
  return (
    <div>
      <Widget title="Review your request" icon={FileSignature}>
        <div className={s.reviewRows}>
          <Row label="Amount" value={fmt(amount)} />
          <Row label="Repay over" value={`${term} months`} />
          <Row label="Monthly repayment" value={`${fmt(sim.perDeduction)} from your pay`} />
          <Row label="What it’s for" value={reasonLabel} />
          {description.trim() && <Row label="Your note" value={description.trim()} />}
        </div>

        <div className={s.schedTableWrap}>
          <table className={s.schedTable}>
            <thead><tr><th>#</th><th>Deduction date</th><th className="num">Amount</th></tr></thead>
            <tbody>
              {sim.schedule.map((d) => (
                <tr key={d.number}>
                  <td data-numeric>{d.number}</td>
                  <td>{dayMonth(d.due_date, LOCALE)}</td>
                  <td className="num" data-numeric>{fmt(d.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p className={s.verdictNote} style={{ marginTop: "var(--space-md)" }}>
          After each deduction you’d have about <strong data-numeric>{fmt(sim.takeHomeAfter)}</strong> of your usual take-home pay.
          {ob.count > 0 && ` You already repay ${fmt(ob.total_monthly_deduction)}/month toward other commitments — this advance would add ${fmt(sim.perDeduction)}.`}
        </p>

        {warnings.length > 0 && <div style={{ marginTop: "var(--space-lg)" }}><Warnings items={warnings} /></div>}

        <div className={s.field} style={{ marginTop: "var(--space-lg)" }}>
          <span className={s.fieldLabel}>Before you send</span>
          <div className={s.consent}>
            {ctx.required_consents.map((c) => (
              <label key={c.type} className={s.consentItem}>
                <input type="checkbox" checked={!!consents[c.type]} onChange={() => onToggleConsent(c.type)} />
                <span>
                  <span className={s.consentLabel}>{c.label}</span>
                  <span className={s.consentPurpose}>{c.purpose}</span>
                </span>
              </label>
            ))}
          </div>
        </div>

        <p className={s.expectation}>
          Your HR team will review this. They may approve it, suggest different terms, or explain why it can’t go ahead.
          Nothing is agreed and no money moves until you accept a final offer.
        </p>
      </Widget>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className={s.reviewRow}>
      <span className={s.reviewLabel}>{label}</span>
      <span className={s.reviewValue}>{value}</span>
    </div>
  );
}
