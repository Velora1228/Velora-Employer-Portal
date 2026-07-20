"use client";

import { useId, useRef, useState } from "react";
import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import s from "./Tabs.module.css";

export interface TabDef {
  id: string;
  label: string;
  icon?: LucideIcon;
  content: ReactNode;
}

/** Accessible tablist: roving tabindex, arrow/Home/End keys, automatic
    activation. Horizontally scrollable on narrow screens. */
export function Tabs({ tabs, defaultId }: { tabs: TabDef[]; defaultId?: string }) {
  const [active, setActive] = useState(defaultId ?? tabs[0]?.id);
  const base = useId();
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (e: React.KeyboardEvent, i: number) => {
    let next = -1;
    if (e.key === "ArrowRight") next = (i + 1) % tabs.length;
    else if (e.key === "ArrowLeft") next = (i - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = tabs.length - 1;
    if (next >= 0) {
      e.preventDefault();
      setActive(tabs[next].id);
      refs.current[next]?.focus();
    }
  };

  const activeTab = tabs.find((t) => t.id === active) ?? tabs[0];

  return (
    <div className={s.wrap}>
      <div className={s.tablist} role="tablist" aria-label="Portfolio views">
        {tabs.map((t, i) => {
          const selected = t.id === active;
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              ref={(el) => { refs.current[i] = el; }}
              role="tab"
              id={`${base}-tab-${t.id}`}
              aria-selected={selected}
              aria-controls={`${base}-panel-${t.id}`}
              tabIndex={selected ? 0 : -1}
              className={s.tab}
              data-selected={selected || undefined}
              onClick={() => setActive(t.id)}
              onKeyDown={(e) => onKeyDown(e, i)}
            >
              {Icon && <Icon aria-hidden strokeWidth={2} />}
              {t.label}
            </button>
          );
        })}
      </div>
      <div
        role="tabpanel"
        id={`${base}-panel-${activeTab.id}`}
        aria-labelledby={`${base}-tab-${activeTab.id}`}
        tabIndex={0}
        className={s.panel}
      >
        {activeTab.content}
      </div>
    </div>
  );
}
