"use client";

import { useId } from "react";
import { Info } from "lucide-react";
import s from "./ui.module.css";

interface Props {
  /** the definition / provenance text — the trust instrument */
  label: string;
  /** Which way the bubble opens. Default "top"; use "bottom" for triggers near
      the top of the viewport (e.g. the topbar) so it isn't clipped off-screen. */
  placement?: "top" | "bottom";
}

/** Small "i" that reveals a metric's definition & provenance on hover/focus.
    Keyboard-reachable and announced via aria-describedby. */
export function InfoTip({ label, placement = "top" }: Props) {
  const id = useId();
  return (
    <span className={s.tipWrap}>
      <button
        type="button"
        className={s.tipTrigger}
        aria-label="What does this mean?"
        aria-describedby={id}
      >
        <Info aria-hidden strokeWidth={2} />
      </button>
      <span role="tooltip" id={id} className={s.tipBubble} data-placement={placement}>
        {label}
      </span>
    </span>
  );
}
