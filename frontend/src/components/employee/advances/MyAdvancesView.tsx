"use client";

import { useRouter } from "next/navigation";
import { Wallet, FileSignature, TriangleAlert, RotateCw, Compass } from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { StatusPill } from "@/components/ui/StatusPill";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { currency } from "@/lib/format";
import { CURRENCY, LOCALE } from "@/lib/employee/fixtures";
import { EMP_REQUEST_STATUS_META } from "@/lib/employee/labels";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeAdvances } from "@/components/employee/hooks";
import type { EmployeeRequestView } from "@/lib/employee/types";
import { AdvanceDetail } from "./AdvanceDetail";
import { RequestTimeline } from "@/components/employee/request/RequestTimeline";
import s from "./advances.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

export function MyAdvancesView() {
  const { uiState, reload } = useEmployee();
  const { data } = useEmployeeAdvances();
  const router = useRouter();
  const messageHr = () => router.push("/employee/help");

  if (uiState === "error") {
    return (
      <div className={s.page}>
        <div className={s.center}>
          <span className={s.centerIcon}><TriangleAlert aria-hidden /></span>
          <div>
            <p className={s.centerTitle}>We couldn’t load this right now</p>
            <p className={s.centerText}>Your data is safe — this is a display error, not a problem with your account. Please try again.</p>
          </div>
          <Button variant="secondary" icon={RotateCw} onClick={reload}>Try again</Button>
        </div>
      </div>
    );
  }
  if (uiState === "loading") {
    return (
      <div className={s.page} aria-busy="true">
        <div className={s.intro}><Skeleton width="12rem" height="1.4rem" /><Skeleton width="26rem" height="1rem" /></div>
        <Skeleton width="100%" height="22rem" radius="var(--radius-xl)" />
      </div>
    );
  }

  const active = data.advances.filter((a) => a.status === "on_track" || a.status === "payment_missed");
  const past = data.advances.filter((a) => a.status === "fully_repaid" || a.status === "closed");
  const showRequests = active.length === 0 && data.requests.length > 0;
  const nothing = active.length === 0 && past.length === 0 && data.requests.length === 0;

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>My advances</h2>
        <p className={s.introSub}>Your balance, repayment schedule and history — repayments come straight from your pay, so there’s nothing to action.</p>
      </div>

      {active.map((a) => <AdvanceDetail key={a.advance_id} advance={a} variant="active" onMessageHr={messageHr} />)}

      {showRequests && data.requests.map((r) => <RequestInProgress key={r.request_id} request={r} onGo={(h) => router.push(h)} />)}

      {nothing && (
        <EmptyState
          icon={Wallet}
          title="No advances yet"
          description="When you take a salary advance, you’ll see its balance, repayment schedule and full history here."
          action={<Button variant="primary" icon={Compass} onClick={() => router.push("/employee/explore")}>Explore an advance</Button>}
        />
      )}

      {past.length > 0 && (
        <>
          <p className={s.prevHead}>Previous advances</p>
          {past.map((a) => <AdvanceDetail key={a.advance_id} advance={a} variant="past" onMessageHr={messageHr} />)}
        </>
      )}
    </div>
  );
}

function RequestInProgress({ request, onGo }: { request: EmployeeRequestView; onGo: (href: string) => void }) {
  const meta = EMP_REQUEST_STATUS_META[request.status];
  const isOffer = request.status === "offer_modified";
  return (
    <Widget title={request.purpose} icon={FileSignature} headerExtra={<StatusPill tone={meta.tone} dot>{meta.label}</StatusPill>}>
      <p className={s.reqMeta}>
        You requested {fmt(request.requested_amount)} over {request.requested_period_months} months.
        {isOffer && request.offer ? ` Your HR team suggested ${fmt(request.offer.offered_amount)} over ${request.offer.offered_period_months} months.` : ""}
      </p>
      <div style={{ marginTop: "var(--space-lg)" }}>
        <RequestTimeline steps={request.timeline} />
      </div>
      {isOffer && (
        <div className={s.reqActions}>
          <Button variant="primary" onClick={() => onGo(`/employee/request?review=${request.request_id}`)}>Review the offer</Button>
        </div>
      )}
    </Widget>
  );
}
