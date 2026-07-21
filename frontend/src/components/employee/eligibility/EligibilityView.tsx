"use client";

import { useRouter } from "next/navigation";
import {
  ShieldCheck, Check, Minus, Clock, TriangleAlert, RotateCw, Compass, Lock,
  CircleDollarSign, ShieldQuestion, type LucideIcon,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { currency } from "@/lib/format";
import { CURRENCY, LOCALE } from "@/lib/employee/fixtures";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeEligibility } from "@/components/employee/hooks";
import type { EmployeeEligibility, EligibilityFactor } from "@/lib/employee/types";
import s from "./eligibility.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

const FACTOR_ICON: Record<EligibilityFactor["status"], LucideIcon> = {
  met: Check,
  limit: Minus,
  blocked: Clock,
};

export function EligibilityView() {
  const { uiState, reload } = useEmployee();
  const { data } = useEmployeeEligibility();
  const router = useRouter();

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

  if (uiState === "loading") return <EligibilitySkeleton />;

  const elig = data;

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Your eligibility</h2>
        <p className={s.introSub}>
          What you can request right now, and exactly how it’s worked out — in plain terms, with no surprises.
        </p>
      </div>

      <HeadlineBand elig={elig} onExplore={() => router.push("/employee/explore")} onViewAdvance={() => router.push("/employee/advances")} />

      <div className={s.grid}>
        <div className={s.colMain}>
          <Widget title="How your amount is worked out" icon={ShieldCheck}>
            <div className={s.rail}>
              {elig.factors.map((f, i) => {
                const Icon = FACTOR_ICON[f.status];
                return (
                  <div key={f.id} className={s.factor} data-status={f.status}>
                    <span className={s.factorRail} aria-hidden>
                      <span className={s.factorIcon}><Icon /></span>
                      {i < elig.factors.length - 1 && <span className={s.factorLine} />}
                    </span>
                    <span className={s.factorBody}>
                      <span className={s.factorLabel}>{f.label}</span>
                      <span className={s.factorDetail}>{f.detail}</span>
                    </span>
                  </div>
                );
              })}
            </div>

            <div className={s.finalRow}>
              <span className={s.finalIcon} aria-hidden><CircleDollarSign /></span>
              <span className={s.finalText}>
                <span className={s.finalLabel}>{elig.has_active_advance ? "Available once your current advance is repaid" : "Available to you"}</span>
                <span className={s.finalValue} data-numeric>{elig.is_eligible || elig.has_active_advance ? `${fmt(elig.max_eligible_amount)}` : "Not available yet"}</span>
              </span>
            </div>
          </Widget>

          {elig.blockers.length > 0 && (
            <div style={{ marginTop: "var(--space-lg)" }}>
              <Widget title={elig.has_active_advance ? "One advance at a time" : "Why it’s not available yet"} icon={elig.has_active_advance ? Lock : Clock}>
                <div className={s.blockers}>
                  {elig.blockers.map((b, i) => (
                    <p key={i} className={s.blocker}><TriangleAlert aria-hidden />{b}</p>
                  ))}
                </div>
              </Widget>
            </div>
          )}
        </div>

        <div className={s.colSide}>
          <Widget title="In summary" icon={CircleDollarSign}>
            <div className={s.summary}>
              <Row label="Available to request" value={elig.is_eligible || elig.has_active_advance ? fmt(elig.max_eligible_amount) : "Not right now"} muted={!elig.is_eligible} />
              <Row label="Repay over" value={`up to ${elig.term_range_months.max} months`} />
              <Row label="Smallest request" value={fmt(elig.min_amount)} />
              <Row
                label="You already repay"
                value={elig.existing_obligations.count > 0 ? `${fmt(elig.existing_obligations.total_monthly_deduction)}/mo` : "Nothing"}
                muted={elig.existing_obligations.count === 0}
              />
              <Row label="Program maximum" value={fmt(elig.policy_limits.max_advance_amount)} />
            </div>
            <div className={s.trust}>
              <ShieldQuestion aria-hidden />
              <span>
                We look at your pay, how long you’ve been here and what you already repay — never a personal credit score.
                You’ll always see the full repayment before anything’s agreed.
              </span>
            </div>
          </Widget>
        </div>
      </div>
    </div>
  );
}

function Row({ label, value, muted }: { label: string; value: string; muted?: boolean }) {
  return (
    <div className={s.sumRow}>
      <span className={s.sumLabel}>{label}</span>
      <span className={s.sumValue} data-muted={muted || undefined} data-numeric>{value}</span>
    </div>
  );
}

function HeadlineBand({ elig, onExplore, onViewAdvance }: { elig: EmployeeEligibility; onExplore: () => void; onViewAdvance: () => void }) {
  let tone: "brand" | "info" | "caution" = "info";
  let Icon: LucideIcon = ShieldCheck;
  let title: React.ReactNode = "Your eligibility";
  let text = "";
  let actions: React.ReactNode = null;

  if (elig.is_eligible) {
    tone = "brand"; Icon = ShieldCheck;
    title = <span className={s.bandAmount} data-numeric>You can request up to {fmt(elig.max_eligible_amount)}</span>;
    text = `Repaid from your pay over up to ${elig.term_range_months.max} months. You’ll always see exactly what you’d repay before anything’s agreed.`;
    actions = <Button variant="primary" icon={Compass} onClick={onExplore}>Explore an advance</Button>;
  } else if (elig.has_active_advance) {
    tone = "info"; Icon = Lock;
    title = "You have an active advance";
    text = `Most people have one advance at a time. Once it’s fully repaid, you’ll be able to request up to ${fmt(elig.max_eligible_amount)} again.`;
    actions = <Button variant="secondary" onClick={onViewAdvance}>View my advance</Button>;
  } else {
    tone = "caution"; Icon = Clock;
    title = "Not available just yet";
    text = elig.blockers[0] ?? "You’re not eligible for an advance right now.";
  }

  return (
    <section className={s.band} data-tone={tone} role="status" aria-label="Your eligibility summary">
      <span className={s.bandIcon} aria-hidden><Icon /></span>
      <div className={s.bandBody}>
        {typeof title === "string" ? <p className={s.bandTitle}>{title}</p> : title}
        <p className={s.bandText}>{text}</p>
        {actions && <div className={s.bandActions}>{actions}</div>}
      </div>
    </section>
  );
}

function EligibilitySkeleton() {
  return (
    <div className={s.page} aria-busy="true">
      <div className={s.intro}>
        <Skeleton width="14rem" height="1.4rem" />
        <Skeleton width="28rem" height="1rem" />
      </div>
      <Skeleton width="100%" height="6.5rem" radius="var(--radius-xl)" />
      <div className={s.grid}>
        <div className={s.colMain}><Skeleton width="100%" height="22rem" radius="var(--radius-xl)" /></div>
        <div className={s.colSide}><Skeleton width="100%" height="16rem" radius="var(--radius-xl)" /></div>
      </div>
    </div>
  );
}
