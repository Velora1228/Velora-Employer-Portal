import s from "./ui.module.css";

interface Props {
  width?: string | number;
  height?: string | number;
  radius?: string;
  className?: string;
}

/** Layout-preserving loading placeholder. Animation auto-disables under
    prefers-reduced-motion (see ui.module.css). */
export function Skeleton({ width = "100%", height = "1rem", radius, className }: Props) {
  return (
    <span
      className={`${s.skeleton} ${className ?? ""}`}
      style={{ display: "block", width, height, borderRadius: radius }}
      aria-hidden
    />
  );
}
