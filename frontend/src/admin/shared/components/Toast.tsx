"use client";

/* ============================================================================
   Minimal toast — DELIBERATELY the simplest thing that works (Slice 0 debt,
   as agreed). It is a real, tiny notification queue, not a system: Companies
   (Slice 2) needs its first "invite sent" confirmation, and we generalize only
   as far as that requires — no framework built in the abstract.
   ========================================================================== */

import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
} from "react";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";
import s from "./Toast.module.css";

type ToastTone = "success" | "error" | "info";
interface Toast {
  id: number;
  tone: ToastTone;
  message: string;
}

interface ToastCtx {
  notify: (message: string, tone?: ToastTone) => void;
}

const Ctx = createContext<ToastCtx | null>(null);

export function useToast(): ToastCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}

const ICON = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
} as const;

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setToasts((t) => t.filter((x) => x.id !== id));
  }, []);

  const notify = useCallback(
    (message: string, tone: ToastTone = "info") => {
      const id = nextId.current++;
      setToasts((t) => [...t, { id, tone, message }]);
      setTimeout(() => dismiss(id), 5000);
    },
    [dismiss],
  );

  return (
    <Ctx.Provider value={{ notify }}>
      {children}
      <div className={s.stack} aria-live="polite" aria-atomic="false">
        {toasts.map((t) => {
          const Icon = ICON[t.tone];
          return (
            <div key={t.id} className={s.toast} data-tone={t.tone} role="status">
              <Icon className={s.icon} aria-hidden strokeWidth={2} />
              <span className={s.message}>{t.message}</span>
              <button
                className={s.close}
                onClick={() => dismiss(t.id)}
                aria-label="Dismiss"
              >
                <X aria-hidden strokeWidth={2.2} />
              </button>
            </div>
          );
        })}
      </div>
    </Ctx.Provider>
  );
}
