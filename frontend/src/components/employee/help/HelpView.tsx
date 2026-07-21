"use client";

import { useEffect, useMemo, useState } from "react";
import {
  LifeBuoy, MessageSquareText, TicketCheck, PhoneCall, ChevronDown, Send, BookOpen,
  Clock, Sparkles, CircleCheck, TriangleAlert, RotateCw, HelpCircle,
} from "lucide-react";
import { Widget } from "@/components/ui/Widget";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { relativeTime } from "@/lib/format";
import { LOCALE } from "@/lib/employee/fixtures";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import { useEmployeeHelp } from "@/components/employee/hooks";
import type { HrMessage } from "@/lib/employee/types";
import s from "./help.module.css";

function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}

type ModalKind = "none" | "ticket" | "callback";

export function HelpView() {
  const { now, uiState, reload, scenario, stale, employee } = useEmployee();
  const { data } = useEmployeeHelp();

  const [sent, setSent] = useState<HrMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [modal, setModal] = useState<ModalKind>("none");
  const [submitted, setSubmitted] = useState(false);

  useEffect(() => { setSent([]); setDraft(""); }, [scenario, stale]);

  const faqGroups = useMemo(() => {
    const groups: { category: string; items: typeof data.faqs }[] = [];
    for (const f of data.faqs) {
      let g = groups.find((x) => x.category === f.category);
      if (!g) { g = { category: f.category, items: [] }; groups.push(g); }
      g.items.push(f);
    }
    return groups;
  }, [data.faqs]);

  if (uiState === "error") {
    return (
      <div className={s.page}>
        <div className={s.center}>
          <span className={s.centerIcon}><TriangleAlert aria-hidden /></span>
          <div>
            <p className={s.centerTitle}>We couldn’t load this right now</p>
            <p className={s.centerText}>Your data is safe — this is a display error. Please try again.</p>
          </div>
          <Button variant="secondary" icon={RotateCw} onClick={reload}>Try again</Button>
        </div>
      </div>
    );
  }
  if (uiState === "loading") {
    return (
      <div className={s.page} aria-busy="true">
        <div className={s.intro}><Skeleton width="10rem" height="1.4rem" /><Skeleton width="28rem" height="1rem" /></div>
        <Skeleton width="100%" height="16rem" radius="var(--radius-xl)" />
        <Skeleton width="100%" height="12rem" radius="var(--radius-xl)" />
      </div>
    );
  }

  const thread = [...data.hrThread, ...sent];
  const send = () => {
    const body = draft.trim();
    if (!body) return;
    setSent((prev) => [...prev, { id: `local-${prev.length}`, from: "you", author: "You", body, at: now.toISOString() }]);
    setDraft("");
  };
  const openModal = (k: ModalKind) => { setModal(k); setSubmitted(false); };
  const closeModal = () => setModal("none");

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h2 className={s.introTitle}>Support</h2>
        <p className={s.introSub}>Whatever you need, your HR team is here — plus answers and guidance whenever you want them. There’s no such thing as a silly question.</p>
      </div>

      {/* Contact HR — the reassurance centrepiece */}
      <div id="messages" className={s.anchor}>
        <Widget title="Your HR team" icon={MessageSquareText}>
          {thread.length === 0 ? (
            <p className={s.threadEmpty}>No messages yet. Your HR team is here whenever you need them — start a conversation below and they’ll get back to you.</p>
          ) : (
            <div className={s.thread}>
              {thread.map((m) => (
                <div key={m.id} className={s.msgRow} data-from={m.from}>
                  <span className={s.msgAvatar} aria-hidden>{m.from === "hr" ? "HR" : initials(employee.name)}</span>
                  <span className={s.bubble}>
                    <span className={s.bubbleAuthor}>{m.author}</span>
                    <span className={s.bubbleBody}>{m.body}</span>
                    <span className={s.bubbleTime}>{relativeTime(m.at, now, LOCALE)}</span>
                  </span>
                </div>
              ))}
            </div>
          )}
          <div className={s.compose}>
            <div className={s.composeRow}>
              <textarea
                className={s.textarea}
                placeholder="Write a message to your HR team…"
                value={draft}
                rows={1}
                onChange={(e) => setDraft(e.target.value)}
                aria-label="Message to your HR team"
              />
              <Button variant="primary" icon={Send} disabled={!draft.trim()} onClick={send}>Send</Button>
            </div>
            <p className={s.composeNote}>Messages are private to you and your HR team. Preview — not delivered in this demo.</p>
          </div>
        </Widget>
      </div>

      {/* Get help your way */}
      <Widget title="Get help your way" icon={LifeBuoy}>
        <div className={s.helpActions}>
          <button className={s.helpCard} onClick={() => openModal("ticket")}>
            <span className={s.helpCardIcon} aria-hidden><TicketCheck /></span>
            <span>
              <span className={s.helpCardTitle}>Raise a ticket</span>
              <span className={s.helpCardText}>Something needs looking into — we’ll track it and follow up.</span>
            </span>
          </button>
          <button className={s.helpCard} onClick={() => openModal("callback")}>
            <span className={s.helpCardIcon} aria-hidden><PhoneCall /></span>
            <span>
              <span className={s.helpCardTitle}>Request a callback</span>
              <span className={s.helpCardText}>Prefer to talk it through? Tell us when suits and we’ll call.</span>
            </span>
          </button>
        </div>
      </Widget>

      {/* FAQ */}
      <Widget title="Questions, answered" icon={HelpCircle}>
        {faqGroups.map((g) => (
          <div key={g.category} className={s.faqGroup}>
            <p className={s.faqGroupLabel}>{g.category}</p>
            {g.items.map((f) => (
              <details key={f.id} className={s.faqItem}>
                <summary>{f.question}<ChevronDown className={s.faqChevron} aria-hidden /></summary>
                <p className={s.faqAnswer}>{f.answer}</p>
              </details>
            ))}
          </div>
        ))}
      </Widget>

      {/* Wellbeing */}
      <Widget title="Financial wellbeing" icon={BookOpen}>
        <div className={s.wellGrid}>
          {data.wellbeing.map((w) => (
            <div key={w.id} className={s.wellCard}>
              <span className={s.wellIcon} aria-hidden><Sparkles /></span>
              <span className={s.wellTitle}>{w.title}</span>
              <span className={s.wellBlurb}>{w.blurb}</span>
              <span className={s.wellMin}><Clock aria-hidden />{w.minutes} min read</span>
            </div>
          ))}
        </div>
      </Widget>

      <Modal open={modal !== "none"} onClose={closeModal}
        title={modal === "callback" ? "Request a callback" : "Raise a ticket"}
        description={submitted ? undefined : (modal === "callback" ? "Tell us when suits and your HR team will call you back." : "Tell us what’s going on and we’ll look into it.")}>
        {submitted ? (
          <div className={s.modalSuccess}>
            <span className={s.modalSuccessIcon}><CircleCheck aria-hidden /></span>
            <p className={s.centerTitle}>{modal === "callback" ? "Callback requested" : "Ticket raised"}</p>
            <p className={s.modalSuccessText}>Thanks — your HR team has it and will be in touch. You’ll see any updates in your notifications.</p>
            <Button variant="primary" onClick={closeModal}>Done</Button>
          </div>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); setSubmitted(true); }}>
            {modal === "ticket" ? (
              <>
                <div className={s.field}><label className={s.fieldLabel} htmlFor="t-sub">Subject</label>
                  <input id="t-sub" className={s.input} required placeholder="A short summary" /></div>
                <div className={s.field}><label className={s.fieldLabel} htmlFor="t-det">Details</label>
                  <textarea id="t-det" className={s.textarea} required placeholder="What’s happening, and anything that would help us understand." /></div>
              </>
            ) : (
              <>
                <div className={s.field}><label className={s.fieldLabel} htmlFor="c-phone">Best number to reach you</label>
                  <input id="c-phone" className={s.input} inputMode="tel" required placeholder="Your phone number" /></div>
                <div className={s.field}><label className={s.fieldLabel} htmlFor="c-time">When suits you?</label>
                  <input id="c-time" className={s.input} required placeholder="e.g. weekday mornings" /></div>
              </>
            )}
            <div className={s.modalActions}>
              <Button variant="primary" type="submit">{modal === "callback" ? "Request callback" : "Raise ticket"}</Button>
              <Button variant="ghost" type="button" onClick={closeModal}>Cancel</Button>
            </div>
            <p className={s.modalNote}>Preview — this isn’t sent to a live system yet.</p>
          </form>
        )}
      </Modal>
    </div>
  );
}
