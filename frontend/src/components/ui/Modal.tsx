"use client";

import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import type { ReactNode } from "react";
import s from "./Modal.module.css";

interface Props {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: ReactNode;
  size?: "md" | "lg";
}

/** Accessible modal rendered through a portal so it escapes any overflow/stacking
    context. Focus moves in on open and is restored on close; Escape and backdrop
    dismiss; background scroll is locked. */
export function Modal({ open, onClose, title, description, children, size = "md" }: Props) {
  const panelRef = useRef<HTMLDivElement>(null);
  const restoreRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    restoreRef.current = document.activeElement as HTMLElement;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    // focus first focusable inside the panel
    const focusable = panelRef.current?.querySelector<HTMLElement>(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    );
    (focusable ?? panelRef.current)?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); onClose(); }
      if (e.key === "Tab" && panelRef.current) {
        const nodes = panelRef.current.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        );
        if (nodes.length === 0) return;
        const first = nodes[0], last = nodes[nodes.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = prevOverflow;
      restoreRef.current?.focus?.();
    };
  }, [open, onClose]);

  if (!open || typeof document === "undefined") return null;
  const titleId = `modal-${title.replace(/\s+/g, "-").toLowerCase()}`;

  return createPortal(
    <div className={s.backdrop} onClick={onClose}>
      <div
        ref={panelRef}
        className={`${s.panel} ${size === "lg" ? s.lg : ""}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
      >
        <header className={s.head}>
          <div>
            <h2 id={titleId} className={s.title}>{title}</h2>
            {description && <p className={s.desc}>{description}</p>}
          </div>
          <button className={s.close} onClick={onClose} aria-label="Close dialog"><X aria-hidden /></button>
        </header>
        <div className={s.body}>{children}</div>
      </div>
    </div>,
    document.body,
  );
}
