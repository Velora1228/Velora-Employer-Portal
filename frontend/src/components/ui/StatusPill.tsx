import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import type { StatusTone } from "@/lib/format";
import s from "./ui.module.css";

interface Props {
  tone: StatusTone;
  children: ReactNode;
  /** icon reinforces meaning beyond color (a11y: never color alone) */
  icon?: LucideIcon;
  /** show a filled dot when no icon is provided */
  dot?: boolean;
  solid?: boolean;
}

/** Status label that always pairs color with a shape or icon + text. */
export function StatusPill({ tone, children, icon: Icon, dot = true, solid = false }: Props) {
  return (
    <span className={s.pill} data-tone={tone} data-solid={solid || undefined}>
      {Icon ? (
        <Icon className={s.pillIcon} aria-hidden strokeWidth={2.25} />
      ) : dot ? (
        <svg className={s.pillShape} viewBox="0 0 8 8" aria-hidden>
          <circle cx="4" cy="4" r="4" fill="currentColor" />
        </svg>
      ) : null}
      {children}
    </span>
  );
}
