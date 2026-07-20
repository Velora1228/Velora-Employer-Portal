"use client";

import { useState } from "react";
import { CalendarDays, ChevronDown } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { useDismiss } from "@/lib/useDismiss";
import { shortDate } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import c from "./controls.module.css";
import t from "./Topbar.module.css";

const TODAY = "2026-07-20";

export function AsOfControl() {
  const { asOf, setAsOf, isHistorical, tenant } = usePortal();
  const [open, setOpen] = useState(false);
  const ref = useDismiss<HTMLDivElement>(open, () => setOpen(false));

  const pick = (d: string) => { setAsOf(d); setOpen(false); };

  return (
    <div className={c.pop} ref={ref}>
      <button
        className={t.asof}
        data-historical={isHistorical || undefined}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <CalendarDays aria-hidden strokeWidth={2} />
        {isHistorical ? shortDate(asOf, tenant.locale) : "Today"}
        <ChevronDown className={c.chevron} aria-hidden />
      </button>
      {open && (
        <div className={`${c.panel} ${c.panelEnd} ${t.asofPanel}`} role="dialog" aria-label="Set as-of date">
          <p className={t.asofNote}>
            View the portal as of a past business date. Every figure re-scopes to
            that date; today is the live view.
          </p>
          <div className={t.asofField}>
            <label className={t.asofLabel} htmlFor="asof-date">Business date</label>
            <input
              id="asof-date"
              type="date"
              className={t.dateInput}
              value={asOf}
              max={TODAY}
              onChange={(e) => e.target.value && pick(e.target.value)}
            />
          </div>
          <div className={t.asofQuick}>
            <Button size="sm" variant={!isHistorical ? "primary" : "secondary"} onClick={() => pick(TODAY)}>
              Today
            </Button>
            <Button size="sm" variant="secondary" onClick={() => pick("2026-06-30")}>Jun 30</Button>
            <Button size="sm" variant="secondary" onClick={() => pick("2026-03-31")}>Mar 31</Button>
          </div>
        </div>
      )}
    </div>
  );
}
