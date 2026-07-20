import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { ArrowRight } from "lucide-react";
import s from "./Widget.module.css";

interface Props {
  title: string;
  icon?: LucideIcon;
  /** small count shown next to the title */
  count?: number | string;
  /** optional right-aligned action in the header */
  action?: { label: string; href: string };
  /** optional custom node in the header (e.g. a filter) */
  headerExtra?: ReactNode;
  /** removes body padding (for edge-to-edge lists/tables) */
  flush?: boolean;
  footer?: ReactNode;
  className?: string;
  labelledBy?: string;
  children: ReactNode;
}

export function Widget({
  title, icon: Icon, count, action, headerExtra, flush, footer, className, children,
}: Props) {
  const headingId = `w-${title.replace(/\s+/g, "-").toLowerCase()}`;
  return (
    <section
      className={`${s.widget} ${className ?? ""}`}
      aria-labelledby={headingId}
    >
      <header className={s.head}>
        <div className={s.headMain}>
          {Icon && <Icon className={s.headIcon} aria-hidden strokeWidth={2} />}
          <h2 id={headingId} className={s.title}>{title}</h2>
          {count !== undefined && count !== null && (
            <span className={s.count} data-numeric>{count}</span>
          )}
        </div>
        {headerExtra}
        {action && (
          <a className={s.action} href={action.href}>
            {action.label}
            <ArrowRight aria-hidden strokeWidth={2} />
          </a>
        )}
      </header>
      <div className={flush ? s.bodyFlush : s.body}>{children}</div>
      {footer && <footer className={s.footer}>{footer}</footer>}
    </section>
  );
}
