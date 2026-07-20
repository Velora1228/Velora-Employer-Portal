import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import s from "./ui.module.css";

interface Props {
  icon: LucideIcon;
  title: string;
  description?: string;
  action?: ReactNode;
}

export function EmptyState({ icon: Icon, title, description, action }: Props) {
  return (
    <div className={s.empty}>
      <span className={s.emptyIcon}>
        <Icon aria-hidden strokeWidth={1.75} />
      </span>
      <p className={s.emptyTitle}>{title}</p>
      {description && <p className={s.emptyDesc}>{description}</p>}
      {action && <div className={s.emptyAction}>{action}</div>}
    </div>
  );
}
