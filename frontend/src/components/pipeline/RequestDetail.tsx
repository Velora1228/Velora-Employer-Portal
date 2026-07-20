"use client";

import { useState } from "react";
import {
  ArrowLeft, ChevronRight, Plus, Minus, CheckCircle2, PencilLine, XCircle, Ban,
  Zap, Lock, ShieldAlert, Cpu, ScrollText, Hash, Clock3,
} from "lucide-react";
import type { HumanDecision, PipelineRequest, Tenant } from "@/lib/types";
import {
  currency, percent, relativeTime, shortDate,
  REQUEST_STATUS_META, APPROVAL_META, RISK_META, CONFIDENCE_META,
} from "@/lib/format";
import { StatusPill } from "@/components/ui/StatusPill";
import { Button } from "@/components/ui/Button";
import s from "./pipeline.module.css";

const REC_ICON = { approve: CheckCircle2, modify: PencilLine, reject: XCircle, not_eligible: Ban } as const;

export function RequestDetail({
  request, tenant, now, canDecide, viewerName, onDecide, onBack,
}: {
  request: PipelineRequest;
  tenant: Tenant;
  now: Date;
  canDecide: boolean;
  viewerName: string;
  onDecide: (id: string, d: HumanDecision) => void;
  onBack: () => void;
}) {
  const cur = (n: number) => currency(n, tenant.currency, tenant.locale);
  const r = request.recommendation;
  const status = REQUEST_STATUS_META[request.status];
  const rec = APPROVAL_META[r.approval_recommendation];
  const RecIcon = REC_ICON[r.approval_recommendation];
  const isPending = request.status === "pending_assessment";
  const isNotEligible = request.status === "not_eligible" || r.eligibility_result === "not_eligible";

  const horizonBinds = r.horizon_capped_period_months < r.requested_period_months;
  const affordabilityBinds = r.affordability_cap_amount < r.requested_amount;

  return (
    <div className={s.detail}>
      <button className={s.back} onClick={onBack}><ArrowLeft aria-hidden /> Back to queue</button>

      <div className={s.dHead}>
        <div className={s.dTitleRow}>
          <h2 className={s.dTitle}>{request.employee_name}</h2>
          <div className={s.dBadges}>
            {request.urgency === "expedited" && <StatusPill tone="caution" icon={Zap}>Expedited</StatusPill>}
            <StatusPill tone={status.tone}>{status.label}</StatusPill>
          </div>
        </div>
        <p className={s.dMeta}>
          {request.employee_external_id} · {request.department} · {request.employment_type.replace(/_/g, " ")} · {cur(request.gross_salary)}/yr
        </p>
        <p className={s.dPurpose}>Purpose: <strong>{request.purpose}</strong> · requested {relativeTime(request.submitted_at, now)}</p>
      </div>

      {isPending ? (
        <div className={s.section}>
          <div className={s.readonlyNote}><Clock3 aria-hidden /> Awaiting engine assessment — the recommendation will appear once scoring completes.</div>
        </div>
      ) : isNotEligible ? (
        <div className={s.section}>
          <div className={s.callout}>
            <ShieldAlert aria-hidden />
            <div className={s.calloutBody}>
              <p className={s.calloutTitle}>Not eligible under current policy</p>
              <div className={s.calloutList}>
                {r.not_eligible_reasons.map((reason, i) => (
                  <span key={i} className={s.calloutItem}>• {reason}</span>
                ))}
              </div>
            </div>
          </div>
        </div>
      ) : (
        <>
          {/* Recommendation */}
          <div className={s.section}>
            <p className={s.sectionTitle}>Engine recommendation</p>
            <div className={s.recCall}>
              <StatusPill tone={rec.tone} icon={RecIcon}>{rec.label}</StatusPill>
              <span className={s.recCallText}>
                {r.approval_recommendation === "reject"
                  ? <>Decline recommended — terms can’t be brought within policy.</>
                  : r.approval_recommendation === "modify"
                  ? <>Approve at <strong>{cur(r.recommended_amount)}</strong> over <strong>{r.recommended_period_months} months</strong>, below the request.</>
                  : <>Approve at <strong>{cur(r.recommended_amount)}</strong> over <strong>{r.recommended_period_months} months</strong>.</>}
              </span>
            </div>
            <div className={s.recMetrics}>
              <div className={s.recMetric}>
                <span className={s.recMetricLabel}>Probability of repayment</span>
                <span className={s.porValue} data-numeric>{percent(r.probability_of_repayment, 0)}</span>
              </div>
              <div className={s.recMetric}>
                <span className={s.recMetricLabel}>Risk score</span>
                <span className={s.recMetricValue} data-numeric>{r.risk_score}<span style={{ color: "var(--faint)", fontWeight: 400, fontSize: "var(--text-sm)" }}> / 100</span></span>
              </div>
              <div className={s.recMetric}>
                <span className={s.recMetricLabel}>Risk class</span>
                <span style={{ marginTop: "0.25rem" }}><StatusPill tone={RISK_META[r.risk_classification].tone}>{RISK_META[r.risk_classification].label}</StatusPill></span>
              </div>
              <div className={s.recMetric}>
                <span className={s.recMetricLabel}>Confidence</span>
                <span style={{ marginTop: "0.25rem" }}><StatusPill tone={CONFIDENCE_META[r.confidence_level].tone} dot>{CONFIDENCE_META[r.confidence_level].label}</StatusPill></span>
              </div>
            </div>
          </div>

          {/* Amount reconciliation */}
          <div className={s.section}>
            <p className={s.sectionTitle}>How the recommended amount was reached</p>
            <div className={s.reconc}>
              <Step label={<>Requested</>} value={`${cur(r.requested_amount)} · ${r.requested_period_months} mo`} />
              {horizonBinds && (
                <Step label={<>Employment-horizon cap</>} bind
                  value={`${r.horizon_capped_period_months} mo`}
                  note={`Term capped from ${r.requested_period_months} months to fit the employment horizon`} />
              )}
              <Step label={<>Affordability cap</>} bind={affordabilityBinds}
                value={cur(r.affordability_cap_amount)}
                note={affordabilityBinds ? "Binding — limits the amount to a prudent share of disposable income" : undefined} />
              <Step final label={<>Recommended</>}
                value={r.recommended_amount > 0 ? `${cur(r.recommended_amount)} · ${r.recommended_period_months} mo` : "No advance"} />
            </div>
          </div>

          {/* Explanation factors */}
          {r.explanation.length > 0 && (
            <div className={s.section}>
              <p className={s.sectionTitle}>What drove the assessment</p>
              <div className={s.factorList}>
                {r.explanation.map((f, i) => (
                  <div className={s.factor} key={i}>
                    <span className={s.factorIcon} data-dir={f.direction} aria-hidden>
                      {f.direction === "positive" ? <Plus strokeWidth={2.5} /> : <Minus strokeWidth={2.5} />}
                    </span>
                    <span className={s.factorLabel}>{f.label}</span>
                    <span className={s.factorWeight} aria-label={`Weight ${Math.round(f.weight * 100)}%`}>
                      <span className={s.factorWeightFill} style={{ width: `${f.weight * 100}%`, background: f.direction === "positive" ? "var(--positive-solid)" : "var(--critical-solid)" }} />
                    </span>
                    <span className={s.factorDetail}>{f.detail}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {/* Decision */}
      {!isPending && (
        <div className={s.section}>
          <p className={s.sectionTitle}>Decision</p>
          <DecisionArea request={request} tenant={tenant} now={now} canDecide={canDecide} viewerName={viewerName} onDecide={onDecide} />
        </div>
      )}

      <div className={s.provenance}>
        <span><Cpu aria-hidden width={13} height={13} /> Model {r.model_version}</span>
        <span><ScrollText aria-hidden width={13} height={13} /> Policy v{r.policy_version}</span>
        <span><Hash aria-hidden width={13} height={13} /> {request.request_id}</span>
      </div>
    </div>
  );
}

function Step({ label, value, note, bind, final }: {
  label: React.ReactNode; value: string; note?: string; bind?: boolean; final?: boolean;
}) {
  return (
    <div className={s.step} data-bind={bind || undefined} data-final={final || undefined}>
      <span className={s.stepRail} aria-hidden><span className={s.stepDot} /><span className={s.stepLine} /></span>
      <div className={s.stepBody}>
        <span className={s.stepLeft}>
          <span className={s.stepLabel}><strong>{label}</strong></span>
          {note && <span className={s.stepNote}>{note}</span>}
        </span>
        <span className={`${s.stepValue} ${final ? s.stepValueFinal : ""}`} data-numeric>{value}</span>
      </div>
    </div>
  );
}

/* --------------------------- Decision workflow -------------------------- */
function DecisionArea({
  request, tenant, now, canDecide, viewerName, onDecide,
}: {
  request: PipelineRequest; tenant: Tenant; now: Date; canDecide: boolean; viewerName: string;
  onDecide: (id: string, d: HumanDecision) => void;
}) {
  const cur = (n: number) => currency(n, tenant.currency, tenant.locale);
  const d = request.decision;

  if (d) {
    const meta = APPROVAL_META[d.action === "modified" ? "modify" : d.action === "approved" ? "approve" : "reject"];
    const Icon = REC_ICON[d.action === "modified" ? "modify" : d.action === "approved" ? "approve" : "reject"];
    return (
      <div className={s.decided}>
        <div className={s.decidedHead}>
          <StatusPill tone={meta.tone} icon={Icon}>
            {d.action === "modified" ? "Approved with changes" : d.action === "approved" ? "Approved" : "Rejected"}
          </StatusPill>
          {d.override_flag && <StatusPill tone="caution">Override</StatusPill>}
        </div>
        <p className={s.decidedMeta}>By <strong>{d.decided_by}</strong> · {shortDate(d.decided_at, tenant.locale)}</p>
        {d.final_amount !== null && (
          <div className={s.decidedTerms}>
            <div className={s.recMetric}><span className={s.recMetricLabel}>Final amount</span><span className={s.recMetricValue} data-numeric>{cur(d.final_amount)}</span></div>
            <div className={s.recMetric}><span className={s.recMetricLabel}>Term</span><span className={s.recMetricValue} data-numeric>{d.final_period_months} mo</span></div>
          </div>
        )}
        {d.reason && <p className={s.decidedReason}>{d.reason}</p>}
      </div>
    );
  }

  if (request.status === "withdrawn") {
    return <div className={s.readonlyNote}><Lock aria-hidden /> Withdrawn by the employee before a decision was made.</div>;
  }

  if (request.status !== "ready_for_review") {
    return <div className={s.readonlyNote}><Lock aria-hidden /> No decision is available for this request.</div>;
  }

  if (!canDecide) {
    return <div className={s.readonlyNote}><Lock aria-hidden /> Decisions are made by a Finance Officer. You have read-only access to the pipeline.</div>;
  }

  return <DecisionForm request={request} tenant={tenant} now={now} viewerName={viewerName} onDecide={onDecide} />;
}

function DecisionForm({
  request, tenant, now, viewerName, onDecide,
}: {
  request: PipelineRequest; tenant: Tenant; now: Date; viewerName: string;
  onDecide: (id: string, d: HumanDecision) => void;
}) {
  const cur = (n: number) => currency(n, tenant.currency, tenant.locale);
  const r = request.recommendation;
  const [mode, setMode] = useState<"none" | "modify" | "reject">("none");
  const [amount, setAmount] = useState(String(r.recommended_amount || r.affordability_cap_amount));
  const [period, setPeriod] = useState(String(r.recommended_period_months || r.horizon_capped_period_months));
  const [reason, setReason] = useState("");

  const decidedAt = new Date(now.getTime()).toISOString();

  const approve = () => onDecide(request.request_id, {
    action: "approved", decided_by: viewerName, decided_at: decidedAt, override_flag: r.approval_recommendation !== "approve",
    final_amount: r.recommended_amount, final_period_months: r.recommended_period_months, reason: reason.trim() || null,
  });
  const modify = () => onDecide(request.request_id, {
    action: "modified", decided_by: viewerName, decided_at: decidedAt, override_flag: true,
    final_amount: Number(amount), final_period_months: Number(period), reason: reason.trim() || null,
  });
  const reject = () => onDecide(request.request_id, {
    action: "rejected", decided_by: viewerName, decided_at: decidedAt, override_flag: r.approval_recommendation !== "reject",
    final_amount: null, final_period_months: null, reason: reason.trim() || null,
  });

  if (mode === "none") {
    return (
      <div className={s.decForm}>
        <div className={s.decisionActions}>
          {r.approval_recommendation !== "reject" && <Button variant="primary" icon={CheckCircle2} onClick={approve}>Approve at recommended</Button>}
          <Button variant="secondary" icon={PencilLine} onClick={() => setMode("modify")}>Modify terms</Button>
          <Button variant="danger" icon={XCircle} onClick={() => setMode("reject")}>Reject</Button>
        </div>
        <p className={s.hint}>Approving accepts the recommended {cur(r.recommended_amount)} over {r.recommended_period_months} months. Modifying or rejecting is recorded as an override for the audit trail.</p>
      </div>
    );
  }

  const reasonRequired = reason.trim().length < 8;
  return (
    <form className={s.decForm} onSubmit={(e) => { e.preventDefault(); mode === "modify" ? modify() : reject(); }}>
      <p className={s.formTitle}>{mode === "modify" ? "Modify and approve" : "Reject this request"}</p>
      {mode === "modify" && (
        <div className={s.decFields}>
          <div className={s.field}>
            <label className={s.fieldLabel} htmlFor="dec-amount">Final amount</label>
            <input id="dec-amount" className={s.input} type="number" min={0} step={100} value={amount} onChange={(e) => setAmount(e.target.value)} />
          </div>
          <div className={s.field}>
            <label className={s.fieldLabel} htmlFor="dec-period">Term (months)</label>
            <input id="dec-period" className={s.input} type="number" min={1} max={r.horizon_capped_period_months} value={period} onChange={(e) => setPeriod(e.target.value)} />
          </div>
        </div>
      )}
      <div className={s.field}>
        <label className={s.fieldLabel} htmlFor="dec-reason">Reason {mode === "reject" ? "(required)" : "(recorded with the decision)"}</label>
        <textarea id="dec-reason" className={s.textarea} value={reason} onChange={(e) => setReason(e.target.value)}
          placeholder={mode === "modify" ? "Why are you changing the terms?" : "Why is this request being declined?"} required={mode === "reject"} />
      </div>
      <div className={s.formButtons}>
        <Button type="submit" variant={mode === "reject" ? "danger" : "primary"} disabled={mode === "reject" && reasonRequired}>
          {mode === "modify" ? "Approve with changes" : "Confirm rejection"}
        </Button>
        <Button type="button" variant="ghost" onClick={() => { setMode("none"); setReason(""); }}>Cancel</Button>
      </div>
      <p className={s.previewNote}>Preview — the decision updates this screen but isn’t persisted to the backend.</p>
    </form>
  );
}
