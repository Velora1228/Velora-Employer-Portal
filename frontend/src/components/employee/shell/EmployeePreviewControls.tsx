"use client";

/* Dev-only preview control — NOT part of the shipped portal (it is removed when
   the live API is wired). It mirrors the employer DemoControls so every
   employee situation and UI state is demoable: switch scenario, force
   loading/error, and toggle stale data. */

import { useState } from "react";
import { FlaskConical, Check } from "lucide-react";
import { useEmployee, type EmployeeUIState } from "@/components/providers/EmployeeProvider";
import type { EmployeeScenario } from "@/lib/employee/fixtures";
import { useDismiss } from "@/lib/useDismiss";
import c from "@/components/shell/controls.module.css";
import t from "@/components/shell/Topbar.module.css";

const SCENARIOS: { id: EmployeeScenario; label: string }[] = [
  { id: "healthy", label: "On track" },
  { id: "behind", label: "Missed deduction" },
  { id: "young", label: "Offer to review" },
  { id: "empty", label: "Brand new" },
];
const STATES: { id: EmployeeUIState; label: string }[] = [
  { id: "ready", label: "Ready" },
  { id: "loading", label: "Loading" },
  { id: "error", label: "Error" },
];

export function EmployeePreviewControls() {
  const { scenario, setScenario, uiState, setUIState, stale, setStale } = useEmployee();
  const [open, setOpen] = useState(false);
  const ref = useDismiss<HTMLDivElement>(open, () => setOpen(false));

  return (
    <div className={c.pop} ref={ref}>
      <button
        className={`${c.ctrl} ${c.ctrlIcon}`}
        data-open={open || undefined}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        aria-label="Preview data and states"
        title="Preview data & states"
      >
        <FlaskConical aria-hidden strokeWidth={2} />
      </button>
      {open && (
        <div className={`${c.panel} ${c.panelEnd}`} role="menu" aria-label="Preview controls">
          <p className={c.panelHead}>Situation</p>
          {SCENARIOS.map((sc) => (
            <button key={sc.id} className={c.menuItem} role="menuitemradio" aria-checked={scenario === sc.id}
              data-selected={scenario === sc.id} onClick={() => setScenario(sc.id)}>
              {sc.label}<span className={c.menuSpacer} />{scenario === sc.id && <Check className={c.check} aria-hidden />}
            </button>
          ))}
          <div className={c.divider} />
          <p className={c.panelHead}>UI state</p>
          <div className={c.segment} role="group" aria-label="UI state">
            {STATES.map((st) => (
              <button key={st.id} className={c.segBtn} data-active={uiState === st.id} onClick={() => setUIState(st.id)}>
                {st.label}
              </button>
            ))}
          </div>
          <div className={c.divider} />
          <button className={c.menuItem} role="menuitemcheckbox" aria-checked={stale}
            data-selected={stale} onClick={() => setStale(!stale)}>
            Stale data<span className={c.menuSpacer} />{stale && <Check className={c.check} aria-hidden />}
          </button>
          <p className={t.demoTag}>Preview only — not part of the shipped portal.</p>
        </div>
      )}
    </div>
  );
}
