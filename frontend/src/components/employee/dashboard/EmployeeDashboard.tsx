"use client";

import { useRouter } from "next/navigation";
import {
  CheckCircle2, TriangleAlert, Sparkles, Info, Wallet, Compass, BookOpen, CalendarClock,
  MessageSquareText, LifeBuoy, TicketCheck, RotateCw, ShieldAlert, FileSignature, Bell,
  HandCoins, ArrowRight, type LucideIcon,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { StatusPill } from "@/components/ui/StatusPill";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { currency, shortDate, relativeTime } from "@/lib/format";
import { CURRENCY, LOCALE } from "@/lib/employee/fixtures";
import { classifyDeduction } from "@/lib/employee/affordability";
import { NOTIFICATION_META, EMP_REQUEST_STATUS_META, ADVANCE_STATUS_META } from "@/lib/employee/labels";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeDashboard } from "@/components/employee/hooks";
import type {
  EmployeeDashboardData, EmployeeNotification, EmployeeAdvanceView, EmployeeRequestView,
} from "@/lib/employee/types";
import s from "./dashboard.module.css";

const fmt = (n: number) => currency(n, CURRENCY, LOCALE);

function greeting(hour: number): string {
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

const ACTION_ICON: Partial<Record<EmployeeNotification["kind"], LucideIcon>> = {
  offer_modified: Sparkles,
  agreement_ready: FileSignature,
  consent_expiring: ShieldAlert,
  action_required: TriangleAlert,
};

/* -------------------------------------------------------------------------- */

export function EmployeeDashboard() {
  const { now, uiState, reload } = useEmployee();
  const { data } = useEmployeeDashboard();
  const router = useRouter();
  const firstName = data.employee.name.split(/\s+/)[0];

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

  if (uiState === "loading") return <DashboardSkeleton greeting={`${greeting(now.getHours())}, ${firstName}`} />;

  const isFirstRun = !data.activeAdvance && !data.openRequest && data.recentActivity.length === 0;

  return (
    <div className={s.page}>
      <div className={s.greeting}>
        <h1 className={s.greetingTitle}>{greeting(now.getHours())}, {firstName}</h1>
        <p className={s.greetingSub}>Here’s where you stand today.</p>
      </div>

      <StandingBand data={data} firstName={firstName} />

      {data.actions.length > 0 && <ActionCenter actions={data.actions} onGo={(h) => router.push(h)} />}

      {isFirstRun ? (
        <FirstRun data={data} onGo={(h) => router.push(h)} />
      ) : (
        <div className={s.grid}>
          <div className={s.colMain}><FinancialSnapshot data={data} /></div>
          <div className={s.colSide}><WaysToHelp data={data} /></div>

          {data.activeAdvance && <div className={s.colMain}><ActiveAdvanceCard advance={data.activeAdvance} data={data} onGo={(h) => router.push(h)} /></div>}
          {!data.activeAdvance && data.openRequest && <div className={s.colMain}><OpenRequestCard request={data.openRequest} onGo={(h) => router.push(h)} /></div>}
          <div className={s.colSide}><RecentActivity data={data} now={now} /></div>

          <div className={s.colMain}><PeopleTeam data={data} now={now} /></div>
          <div className={s.colSide}><Tips data={data} /></div>

          <div className={s.colFull}><SupportStrip /></div>
        </div>
      )}
    </div>
  );
}

/* ---- Standing band ------------------------------------------------------- */

function StandingBand({ data, firstName }: { data: EmployeeDashboardData; firstName: string }) {
  const a = data.activeAdvance;
  const offer = data.actions.find((n) => n.kind === "offer_modified");
  const next = data.nextDeduction;

  let tone: "positive" | "caution" | "brand" | "info" = "info";
  let Icon: LucideIcon = Info;
  let title = `Welcome back, ${firstName}`;
  let text = "Here’s where things stand.";

  if (offer) {
    tone = "brand"; Icon = Sparkles;
    title = "Your HR team suggested new terms";
    text = "They’ve proposed an offer for your recent request. Nothing is agreed and no money moves until you review it and accept — take a look whenever you’re ready.";
  } else if (a && a.status === "payment_missed") {
    tone = "caution"; Icon = TriangleAlert;
    title = "A deduction didn’t go through";
    text = "Your last payroll deduction couldn’t be taken — this can happen if your pay changed. There’s nothing you need to fix right now; we’ll try again on your next payday, and your HR team is here if anything’s changed.";
  } else if (a && a.status === "on_track") {
    tone = "positive"; Icon = CheckCircle2;
    title = `You’re on track, ${firstName}`;
    text = next
      ? `Your next repayment of ${fmt(next.amount)} comes out of your pay on ${shortDate(next.date, LOCALE)} — taken care of automatically. There’s nothing you need to do.`
      : "Your advance is being repaid automatically from your pay. There’s nothing you need to do.";
  } else if (data.eligibility.is_eligible) {
    tone = "info"; Icon = Sparkles;
    title = "You’re in good shape";
    text = "You’ve nothing to repay right now. Whenever you need to bring some of your pay forward, you can explore an advance — you’ll always see exactly what you’d repay before anything’s agreed.";
  }

  return (
    <section className={s.band} data-tone={tone} role="status" aria-label="Your standing">
      <span className={s.bandIcon} aria-hidden><Icon /></span>
      <div className={s.bandBody}>
        <p className={s.bandTitle}>{title}</p>
        <p className={s.bandText}>{text}</p>
      </div>
    </section>
  );
}

/* ---- Action Center ------------------------------------------------------- */

function ActionCenter({ actions, onGo }: { actions: EmployeeNotification[]; onGo: (href: string) => void }) {
  return (
    <Widget title="Needs you" icon={Bell} count={actions.length}>
      <div className={s.actions}>
        {actions.map((n) => {
          const tone = NOTIFICATION_META[n.kind].tone === "brand" ? "brand" : "caution";
          const Icon = ACTION_ICON[n.kind] ?? TriangleAlert;
          return (
            <div key={n.id} className={s.action} data-tone={tone}>
              <span className={s.actionIcon} aria-hidden><Icon /></span>
              <div className={s.actionBody}>
                <p className={s.actionTitle}>{n.title}</p>
                <p className={s.actionText}>{n.body}</p>
              </div>
              {n.action && (
                <Button variant={tone === "brand" ? "primary" : "secondary"} size="sm" onClick={() => onGo(n.action!.href)}>
                  {n.action.label}
                </Button>
              )}
            </div>
          );
        })}
      </div>
    </Widget>
  );
}

/* ---- Financial Snapshot -------------------------------------------------- */

function FinancialSnapshot({ data }: { data: EmployeeDashboardData }) {
  const net = data.employee.net_monthly;
  const committed = data.eligibility.existing_obligations.total_monthly_deduction;
  const left = Math.max(0, net - committed);
  const ceiling = data.eligibility.policy_limits.max_deduction_pct_of_disposable_income;
  const band = classifyDeduction(net > 0 ? committed / net : 0, ceiling);

  const verdict =
    band === "comfortable" ? "You’ve got comfortable room this month."
    : band === "stretched" ? "Your repayments are manageable this month."
    : "A big share of your pay is committed this month.";
  const verdictTone = band === "comfortable" ? "positive" : band === "stretched" ? "caution" : "critical";

  const leftPct = net > 0 ? (left / net) * 100 : 100;
  const committedPct = 100 - leftPct;

  const elig = data.eligibility;
  const availableValue = elig.has_active_advance
    ? "After this advance"
    : elig.is_eligible ? fmt(elig.max_eligible_amount) : "Not right now";

  return (
    <Widget
      title="Your money this month"
      icon={Wallet}
      action={{ label: "How this is worked out", href: "/employee/eligibility" }}
    >
      <p className={s.snapVerdict}>
        <span className={s.snapVerdictDot} data-tone={verdictTone} aria-hidden />
        {verdict}
      </p>
      <p className={s.snapSub}>
        {fmt(left)} of your {fmt(net)} take-home is yours after repayments.
      </p>

      <div className={s.headroom}>
        <div className={s.headroomBar} role="img" aria-label={`${fmt(left)} left for you of ${fmt(net)} take-home pay`}>
          <span className={s.headroomLeft} style={{ width: `${leftPct}%` }} />
          <span className={s.headroomCommitted} style={{ width: `${committedPct}%` }} />
        </div>
        <div className={s.headroomLegend}>
          <span className={s.legendItem}><span className={s.legendDot} data-kind="left" aria-hidden /> Left for you <span className={s.legendStrong} data-numeric>{fmt(left)}</span></span>
          <span className={s.legendItem}><span className={s.legendDot} data-kind="committed" aria-hidden /> Committed to repayments <span className={s.legendStrong} data-numeric>{fmt(committed)}</span></span>
        </div>
      </div>

      <div className={s.snapFacts}>
        <Fact label="Take-home after repayments" value={fmt(left)} hint="each month" />
        <Fact
          label="Outstanding balance"
          value={data.activeAdvance ? fmt(data.activeAdvance.outstanding) : "None"}
          muted={!data.activeAdvance}
        />
        <Fact
          label="Next payroll deduction"
          value={data.nextDeduction ? fmt(data.nextDeduction.amount) : "—"}
          hint={data.nextDeduction ? shortDate(data.nextDeduction.date, LOCALE) : "Nothing scheduled"}
          muted={!data.nextDeduction}
        />
        <Fact
          label="Available to request"
          value={availableValue}
          hint={!elig.has_active_advance && elig.is_eligible ? "up to" : undefined}
          muted={elig.has_active_advance || !elig.is_eligible}
        />
      </div>
    </Widget>
  );
}

function Fact({ label, value, hint, muted }: { label: string; value: string; hint?: string; muted?: boolean }) {
  return (
    <div className={s.snapFact}>
      <span className={s.snapFactLabel}>{label}</span>
      <span className={s.snapFactValue} data-muted={muted || undefined} data-numeric>{value}</span>
      {hint && <span className={s.snapFactHint}>{hint}</span>}
    </div>
  );
}

/* ---- Active advance ------------------------------------------------------ */

function ActiveAdvanceCard({ advance, onGo }: { advance: EmployeeAdvanceView; data: EmployeeDashboardData; onGo: (href: string) => void }) {
  const progress = advance.principal > 0 ? advance.amount_repaid / advance.principal : 0;
  const meta = ADVANCE_STATUS_META[advance.status];
  const remaining = advance.installments_total - advance.installments_paid;
  const missed = advance.status === "payment_missed";

  return (
    <Widget title="Your advance" icon={HandCoins} action={{ label: "View schedule", href: "/employee/advances" }}>
      <div className={s.advHead}>
        <span className={s.advPurpose}>{advance.purpose}</span>
        <StatusPill tone={meta.tone} dot>{meta.label}</StatusPill>
      </div>

      <div className={s.advAmounts}>
        <span className={s.advRepaid} data-numeric>{fmt(advance.amount_repaid)}</span>
        <span className={s.advOf}>of {fmt(advance.principal)} repaid</span>
      </div>

      <div className={s.meter} role="meter" aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100} aria-label="Repayment progress">
        <span className={s.meterFill} data-tone={missed ? "caution" : undefined} style={{ width: `${Math.max(4, Math.round(progress * 100))}%` }} />
      </div>
      <p className={s.advCaption}>
        {advance.installments_paid} of {advance.installments_total} repayments made
        {advance.next_due_date && advance.next_amount != null && !missed
          ? ` · next ${fmt(advance.next_amount)} on ${shortDate(advance.next_due_date, LOCALE)}`
          : ""}
      </p>

      {missed ? (
        <div className={s.reassure}>
          <TriangleAlert aria-hidden style={{ color: "var(--caution-fg)" }} />
          <span>A recent deduction didn’t clear — there’s nothing to fix right now, and we’ll try again next payday. If your pay has changed, <button className={s.linkBtn} onClick={() => onGo("/employee/help")}>message your HR team</button>.</span>
        </div>
      ) : (
        <div className={s.reassure}>
          <CheckCircle2 aria-hidden />
          <span>Repayments are taken automatically from your pay each payday. There’s nothing you need to do.</span>
        </div>
      )}

      <div className={s.advGrid}>
        <Fact label="Outstanding" value={fmt(advance.outstanding)} />
        <Fact label="Repayments left" value={String(remaining)} hint={`of ${advance.installments_total}`} />
        <Fact label="Disbursed to" value={`•••• ${advance.disbursed_to_last4}`} muted />
      </div>
    </Widget>
  );
}

/* ---- Open request (no advance yet) --------------------------------------- */

function OpenRequestCard({ request, onGo }: { request: EmployeeRequestView; onGo: (href: string) => void }) {
  const meta = EMP_REQUEST_STATUS_META[request.status];
  const isOffer = request.status === "offer_modified";
  return (
    <Widget title="Your request" icon={FileSignature} action={{ label: "View details", href: "/employee/advances" }}>
      <div className={s.advHead}>
        <span className={s.advPurpose}>{request.purpose} · {fmt(request.requested_amount)}</span>
        <StatusPill tone={meta.tone} dot>{meta.label}</StatusPill>
      </div>
      <p className={s.advCaption}>
        You requested {fmt(request.requested_amount)} over {request.requested_period_months} months.
        {isOffer && request.offer
          ? ` Your HR team suggested ${fmt(request.offer.offered_amount)} over ${request.offer.offered_period_months} months.`
          : ""}
      </p>
      {isOffer && (
        <div className={s.bandActions}>
          <Button variant="primary" size="sm" onClick={() => onGo(`/employee/request?review=${request.request_id}`)}>Review the offer</Button>
        </div>
      )}
    </Widget>
  );
}

/* ---- Ways Velora can help (extensible slot) ------------------------------ */

function WaysToHelp({ data }: { data: EmployeeDashboardData }) {
  const elig = data.eligibility;
  const canExplore = elig.is_eligible && !elig.has_active_advance;

  return (
    <Widget title="Ways Velora can help" icon={Sparkles}>
      <div className={s.helpGrid}>
        {canExplore ? (
          <a className={s.helpCard} data-primary="true" href="/employee/explore">
            <span className={s.helpCardIcon} aria-hidden><Compass /></span>
            <span className={s.helpCardTitle}>Explore an advance <ArrowRight size={14} aria-hidden /></span>
            <span className={s.helpCardText}>See what bringing some pay forward would mean — no commitment.</span>
          </a>
        ) : (
          <a className={s.helpCard} href="/employee/eligibility">
            <span className={s.helpCardIcon} aria-hidden><HandCoins /></span>
            <span className={s.helpCardTitle}>When you need it again <ArrowRight size={14} aria-hidden /></span>
            <span className={s.helpCardText}>{elig.has_active_advance ? "You can request another advance once this one’s fully repaid." : "See what you’d be able to request."}</span>
          </a>
        )}
        <a className={s.helpCard} href="/employee/help">
          <span className={s.helpCardIcon} aria-hidden><BookOpen /></span>
          <span className={s.helpCardTitle}>Financial guidance <ArrowRight size={14} aria-hidden /></span>
          <span className={s.helpCardText}>Short, practical reads to help you plan with confidence.</span>
        </a>
      </div>
    </Widget>
  );
}

/* ---- Recent activity ----------------------------------------------------- */

function RecentActivity({ data, now }: { data: EmployeeDashboardData; now: Date }) {
  return (
    <Widget title="Recent activity" icon={CalendarClock}>
      {data.recentActivity.length === 0 ? (
        <p className={s.snapSub}>Nothing yet — your activity will appear here.</p>
      ) : (
        <div className={s.timeline}>
          {data.recentActivity.map((e, i) => (
            <div key={e.id} className={s.tItem}>
              <span className={s.tRail} aria-hidden>
                <span className={s.tDot} data-kind={e.kind} />
                {i < data.recentActivity.length - 1 && <span className={s.tLine} />}
              </span>
              <span className={s.tBody}>
                <span className={s.tSummary}>{e.summary}</span>
                <span className={s.tTime}>{relativeTime(e.at, now, LOCALE)}</span>
              </span>
            </div>
          ))}
        </div>
      )}
    </Widget>
  );
}

/* ---- From your People team ----------------------------------------------- */

function PeopleTeam({ data, now }: { data: EmployeeDashboardData; now: Date }) {
  const latest = data.hrMessages[data.hrMessages.length - 1];
  return (
    <Widget title="From your People team" icon={MessageSquareText} action={{ label: "Open messages", href: "/employee/help" }}>
      {!latest ? (
        <p className={s.snapSub}>No messages right now. Your HR team is always a message away if you need them.</p>
      ) : (
        <div className={s.msg}>
          <div className={s.msgHead}>
            <span className={s.msgAvatar} aria-hidden>HR</span>
            <span className={s.msgAuthor}>{latest.author}</span>
            <span className={s.msgTime}>· {relativeTime(latest.at, now, LOCALE)}</span>
          </div>
          <p className={s.msgBody}>{latest.body}</p>
        </div>
      )}
    </Widget>
  );
}

/* ---- Tips ---------------------------------------------------------------- */

function Tips({ data }: { data: EmployeeDashboardData }) {
  return (
    <Widget title="Financial wellbeing" icon={BookOpen} action={{ label: "More", href: "/employee/help" }}>
      <div className={s.tips}>
        {data.tips.slice(0, 2).map((t) => (
          <div key={t.id} className={s.tipItem}>
            <span className={s.tipIcon} aria-hidden><Sparkles /></span>
            <span>
              <span className={s.tipTitle}>{t.title}</span>
              <span className={s.tipBlurb}> — {t.blurb}</span>
            </span>
          </div>
        ))}
      </div>
    </Widget>
  );
}

/* ---- Support strip ------------------------------------------------------- */

function SupportStrip() {
  return (
    <Widget title="Support" icon={LifeBuoy}>
      <div className={s.support}>
        <a className={s.supportLink} href="/employee/help"><MessageSquareText aria-hidden /><span className={s.supportLabel}><b>Contact HR</b><span>Ask a question or share a change</span></span></a>
        <a className={s.supportLink} href="/employee/help"><TicketCheck aria-hidden /><span className={s.supportLabel}><b>Raise a ticket</b><span>Something needs looking into</span></span></a>
        <a className={s.supportLink} href="/employee/help"><LifeBuoy aria-hidden /><span className={s.supportLabel}><b>Help & FAQs</b><span>How advances and repayments work</span></span></a>
      </div>
    </Widget>
  );
}

/* ---- First-run activation ------------------------------------------------ */

function FirstRun({ data, onGo }: { data: EmployeeDashboardData; onGo: (href: string) => void }) {
  return (
    <div className={s.grid}>
      <div className={s.colFull}>
        <Widget title="How Velora works" icon={Info}>
          <div className={s.steps}>
            <div className={s.step}>
              <span className={s.stepNum} aria-hidden>1</span>
              <span className={s.stepTitle}>Explore &amp; request</span>
              <span className={s.stepText}>See exactly what you’d repay, then request an amount that works for you.</span>
            </div>
            <div className={s.step}>
              <span className={s.stepNum} aria-hidden>2</span>
              <span className={s.stepTitle}>Your HR team reviews</span>
              <span className={s.stepText}>They approve it or suggest terms — nothing’s agreed until you accept.</span>
            </div>
            <div className={s.step}>
              <span className={s.stepNum} aria-hidden>3</span>
              <span className={s.stepTitle}>Repaid automatically</span>
              <span className={s.stepText}>Repayments come from your pay each payday. No transfers, no reminders.</span>
            </div>
          </div>
          {data.eligibility.is_eligible && (
            <div className={s.bandActions}>
              <Button variant="primary" icon={Compass} onClick={() => onGo("/employee/explore")}>Explore an advance</Button>
              <Button variant="ghost" onClick={() => onGo("/employee/eligibility")}>See what you can request</Button>
            </div>
          )}
        </Widget>
      </div>
      <div className={s.colMain}><FinancialSnapshot data={data} /></div>
      <div className={s.colSide}><Tips data={data} /></div>
      <div className={s.colFull}><SupportStrip /></div>
    </div>
  );
}

/* ---- Loading skeleton (layout-preserving) -------------------------------- */

function DashboardSkeleton({ greeting }: { greeting: string }) {
  return (
    <div className={s.page} aria-busy="true">
      <div className={s.greeting}>
        <h1 className={s.greetingTitle}>{greeting}</h1>
        <Skeleton width="18rem" height="1rem" />
      </div>
      <Skeleton width="100%" height="6.5rem" radius="var(--radius-xl)" />
      <div className={s.skelRow}>
        <Skeleton width="100%" height="18rem" radius="var(--radius-xl)" />
        <Skeleton width="100%" height="18rem" radius="var(--radius-xl)" />
      </div>
      <div className={s.skelRow}>
        <Skeleton width="100%" height="14rem" radius="var(--radius-xl)" />
        <Skeleton width="100%" height="14rem" radius="var(--radius-xl)" />
      </div>
    </div>
  );
}
