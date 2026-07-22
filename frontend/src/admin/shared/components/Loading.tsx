"use client";

import s from "./Loading.module.css";

/** Full-viewport spinner for pre-render states (session resolving, redirects). */
export function FullPageSpinner({ label }: { label?: string }) {
  return (
    <div className={s.full} role="status" aria-live="polite">
      <span className={s.spinner} aria-hidden />
      {label && <p className={s.label}>{label}</p>}
    </div>
  );
}

/** Full-viewport message wall (e.g. wrong-audience access notice). */
export function FullPageMessage({ title, body }: { title: string; body: string }) {
  return (
    <div className={s.full}>
      <div className={s.card}>
        <h1 className={s.title}>{title}</h1>
        <p className={s.body}>{body}</p>
      </div>
    </div>
  );
}

/** Inline skeleton block for content-area loading within the shell. */
export function SkeletonBlock({ height = 96 }: { height?: number }) {
  return <div className={s.skeleton} style={{ height }} aria-hidden />;
}
