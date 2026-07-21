"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Sparkles, CircleCheck, MessageSquareText } from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { currency } from "@/lib/format";
import { CURRENCY, LOCALE, buildEmployeeRequestView } from "@/lib/employee/fixtures";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import type { RequestContext, EmployeeRequestView } from "@/lib/employee/types";
import { runSimulation } from "./simulator";
import { RequestTimeline } from "./RequestTimeline";
import s from "./request.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

export function OfferReview({ ctx, request }: { ctx: RequestContext; request: EmployeeRequestView }) {
  const router = useRouter();
  const { scenario } = useEmployee();
  const [action, setAction] = useState<"none" | "accepted" | "declined">("none");
  const offer = request.offer!;

  const asked = runSimulation(ctx, request.requested_amount, request.requested_period_months);
  const suggested = runSimulation(ctx, offer.offered_amount, offer.offered_period_months);

  if (action !== "none") {
    // Optimistic: rebuild the request view under the chosen action.
    const updated = buildEmployeeRequestView(scenario, action) ?? request;
    const accepted = action === "accepted";
    return (
      <div className={s.page}>
        <div className={s.success}>
          <span className={s.successIcon} style={accepted ? undefined : { background: "var(--surface-3)", color: "var(--muted)" }}>
            {accepted ? <CircleCheck aria-hidden /> : <MessageSquareText aria-hidden />}
          </span>
          <div>
            <p className={s.successTitle}>{accepted ? "Offer accepted" : "Offer declined"}</p>
            <p className={s.successText}>
              {accepted
                ? `Your advance of ${fmt(offer.offered_amount)} is on its way. We’ll let you know as soon as it reaches your account, and repayments will start from your next payday.`
                : "That’s completely okay — declining won’t affect any future requests. You can start a fresh request whenever you’re ready."}
            </p>
          </div>
          <Button variant={accepted ? "primary" : "secondary"} onClick={() => router.push("/employee")}>Back to dashboard</Button>
        </div>
        <div style={{ maxWidth: "34rem", marginInline: "auto", width: "100%" }}>
          <Widget title="Your request" icon={Sparkles}>
            <RequestTimeline steps={updated.timeline} />
          </Widget>
        </div>
        <p className={s.previewNote}>Preview — your response updates this screen but isn’t saved to a live system yet.</p>
      </div>
    );
  }

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Your HR team suggested new terms</h2>
        <p className={s.introSub}>
          Have a look at what they’ve proposed. Nothing is agreed and no money moves until you accept — and declining is always fine.
        </p>
      </div>

      <Widget title={request.purpose} icon={Sparkles} labelledBy="offer">
        <div className={s.offerCols} id="offer">
          <div className={s.offerCol} data-variant="asked">
            <p className={s.offerColHead}>You asked for</p>
            <p className={s.offerFig} data-numeric>{fmt(request.requested_amount)}</p>
            <p className={s.offerLine}>over {request.requested_period_months} months</p>
            <p className={s.offerLine} data-numeric>≈ {fmt(asked.perDeduction)}/month</p>
          </div>
          <div className={s.offerCol} data-variant="suggested">
            <p className={s.offerColHead}>Your HR team suggests</p>
            <p className={s.offerFig} data-numeric>{fmt(offer.offered_amount)}</p>
            <p className={s.offerLine}>over {offer.offered_period_months} months</p>
            <p className={s.offerLine} data-numeric>≈ {fmt(suggested.perDeduction)}/month</p>
          </div>
        </div>

        {offer.reason_plain && (
          <p className={s.offerNote}>
            <strong>Why:</strong> {offer.reason_plain}
          </p>
        )}

        <p className={s.verdictNote} style={{ marginTop: "var(--space-md)" }}>
          With their suggested terms, you’d have about <strong data-numeric>{fmt(suggested.takeHomeAfter)}</strong> of your usual take-home pay each month while repaying.
        </p>

        <div className={s.offerActions}>
          <Button variant="primary" onClick={() => setAction("accepted")}>Accept these terms</Button>
          <Button variant="secondary" onClick={() => setAction("declined")}>Decline</Button>
        </div>
        <p className={s.offerReassure}>Declining won’t affect any future requests. You’re never under any pressure to proceed.</p>
      </Widget>
    </div>
  );
}
