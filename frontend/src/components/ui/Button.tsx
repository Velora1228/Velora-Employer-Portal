import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import s from "./ui.module.css";

type Variant = "primary" | "secondary" | "ghost" | "danger";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: "sm" | "md";
  icon?: LucideIcon;
  children?: ReactNode;
}

export function Button({
  variant = "secondary", size = "md", icon: Icon, children, className, ...rest
}: Props) {
  return (
    <button
      className={[s.btn, s[variant], size === "sm" ? s.sm : "", className].filter(Boolean).join(" ")}
      {...rest}
    >
      {Icon && <Icon className={s.btnIcon} aria-hidden strokeWidth={2} />}
      {children}
    </button>
  );
}
