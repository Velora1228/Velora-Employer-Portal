"use client";

/* Presentational KPI tile for the overview dashboard — status FIRST, number
   second. Carries NO domain logic: each module owns a summary component that
   computes {headline, caption, tone} from its existing query and renders this.
   The dashboard only assembles those summaries. */

import Link from "next/link";
import s from "./SummaryTile.module.css";

export type SummaryTone = "positive" | "caution" | "critical" | "info" | "neutral";

export function SummaryTile({
  href,
  label,
  headline,
  caption,
  tone = "neutral",
}: {
  href: string;
  label: string;
  headline: string; // the answer to the operator's question, shown first
  caption?: string; // secondary detail (the number / context), shown second
  tone?: SummaryTone;
}) {
  return (
    <Link href={href} className={s.tile} data-tone={tone}>
      <span className={s.label}>{label}</span>
      <span className={s.headline}>
        <span className={s.dot} aria-hidden />
        {headline}
      </span>
      {caption && <span className={s.caption}>{caption}</span>}
    </Link>
  );
}
