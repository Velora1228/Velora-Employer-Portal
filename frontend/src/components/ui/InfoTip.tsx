"use client";

import { useId } from "react";
import { Info } from "lucide-react";
import s from "./ui.module.css";

interface Props {
  /** the definition / provenance text — the trust instrument */
  label: string;
}

/** Small "i" that reveals a metric's definition & provenance on hover/focus.
    Keyboard-reachable and announced via aria-describedby. */
export function InfoTip({ label }: Props) {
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
      <span role="tooltip" id={id} className={s.tipBubble}>
        {label}
      </span>
    </span>
  );
}
