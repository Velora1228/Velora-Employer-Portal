"use client";

import { useState } from "react";
import { FlaskConical, ChevronDown, Check } from "lucide-react";
import { usePortal, type UIState } from "@/components/providers/PortalProvider";
import { ROLE_LABELS, type Role } from "@/lib/permissions";
import type { Scenario } from "@/lib/fixtures";
import { useDismiss } from "@/lib/useDismiss";
import c from "./controls.module.css";
import t from "./Topbar.module.css";

const SCENARIOS: { id: Scenario; label: string }[] = [
  { id: "healthy", label: "Healthy" },
  { id: "young", label: "Young" },
  { id: "empty", label: "Empty" },
];
const STATES: { id: UIState; label: string }[] = [
  { id: "ready", label: "Ready" },
  { id: "loading", label: "Loading" },
  { id: "error", label: "Error" },
];
const ROLES: Role[] = ["company_admin", "finance_officer", "hr_manager", "compliance_officer"];

/** Preview affordance — lets a reviewer walk every data & permission state.
    Not part of the shipped portal; removed when wired to the live API. */
export function DemoControls() {
  const {
    scenario, setScenario, stale, setStale, uiState, setUIState, viewer, setRole,
  } = usePortal();
  const [open, setOpen] = useState(false);
  const ref = useDismiss<HTMLDivElement>(open, () => setOpen(false));

  return (
    <div className={c.pop} ref={ref}>
      <button
        className={c.ctrl}
        data-open={open || undefined}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        title="Preview data & states"
      >
        <FlaskConical aria-hidden strokeWidth={2} />
        <span className={t.hideSm}>Preview</span>
        <ChevronDown className={c.chevron} aria-hidden />
      </button>
      {open && (
        <div className={`${c.panel} ${c.panelEnd}`} role="dialog" aria-label="Preview data and states">
          <p className={c.panelHead}>Portfolio</p>
          <div className={c.segment} style={{ margin: "0 6px 6px" }}>
            {SCENARIOS.map((sc) => (
              <button
                key={sc.id}
                className={c.segBtn}
                data-active={scenario === sc.id || undefined}
                onClick={() => setScenario(sc.id)}
              >
                {sc.label}
              </button>
            ))}
          </div>

          <p className={c.panelHead}>State</p>
          <div className={c.segment} style={{ margin: "0 6px 6px" }}>
            {STATES.map((st) => (
              <button
                key={st.id}
                className={c.segBtn}
                data-active={uiState === st.id || undefined}
                onClick={() => setUIState(st.id)}
              >
                {st.label}
              </button>
            ))}
          </div>

          <button className={c.menuItem} onClick={() => setStale(!stale)} data-selected={stale || undefined}>
            {stale ? <Check className={c.check} aria-hidden /> : <span style={{ width: "1rem" }} aria-hidden />}
            Stale recompute
          </button>

          <div className={c.divider} />
          <p className={c.panelHead}>View as role</p>
          {ROLES.map((r) => (
            <button
              key={r}
              className={c.menuItem}
              data-selected={viewer.role === r || undefined}
              onClick={() => setRole(r)}
            >
              {viewer.role === r ? <Check className={c.check} aria-hidden /> : <span style={{ width: "1rem" }} aria-hidden />}
              {ROLE_LABELS[r]}
            </button>
          ))}
          <p className={t.demoTag}>Preview data — not part of the shipped portal.</p>
        </div>
      )}
    </div>
  );
}
