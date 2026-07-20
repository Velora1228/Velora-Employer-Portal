"use client";

import { usePathname } from "next/navigation";
import { Menu, Search, History } from "lucide-react";
import { NAV } from "@/lib/nav";
import { usePortal } from "@/components/providers/PortalProvider";
import { shortDate } from "@/lib/format";
import { FreshnessIndicator } from "./FreshnessIndicator";
import { AsOfControl } from "./AsOfControl";
import { ThemeToggle } from "./ThemeToggle";
import { UserMenu } from "./UserMenu";
import { DemoControls } from "./DemoControls";
import c from "./controls.module.css";
import t from "./Topbar.module.css";

function usePageTitle(): string {
  const pathname = usePathname();
  for (const g of NAV) {
    for (const i of g.items) {
      if (i.href === "/" ? pathname === "/" : pathname.startsWith(i.href)) return i.label;
    }
  }
  return "Operations";
}

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const title = usePageTitle();
  const { setCmdkOpen, isHistorical, asOf, setAsOf, tenant } = usePortal();

  return (
    <div className={t.stickyWrap}>
      <header className={t.topbar}>
        <button className={t.menuBtn} onClick={onMenu} aria-label="Open navigation">
          <Menu aria-hidden />
        </button>
        <div className={t.heading}>
          <span className={t.crumb}>Velora</span>
          <h1 className={t.pageTitle}>{title}</h1>
        </div>

        <div className={t.spacer} />

        <div className={t.right}>
          <span className={t.searchWrap}>
            <button className={c.search} onClick={() => setCmdkOpen(true)} aria-label="Search (Command or Control K)">
              <Search aria-hidden strokeWidth={2} />
              <span className={c.searchText}>Search…</span>
              <span className={c.kbd}><kbd>⌘</kbd><kbd>K</kbd></span>
            </button>
          </span>

          <span className={t.hideSm}><FreshnessIndicator /></span>
          <AsOfControl />
          <span className={t.sep} aria-hidden />
          <DemoControls />
          <ThemeToggle />
          <UserMenu />
        </div>
      </header>

      {isHistorical && (
        <div className={t.histBanner} role="status">
          <History aria-hidden />
          <span>
            Viewing the portal as of <strong>{shortDate(asOf, tenant.locale)}</strong>. Figures reflect that business date, not today.
          </span>
          <button className={t.histReset} onClick={() => setAsOf("2026-07-20")}>Return to today</button>
        </div>
      )}
    </div>
  );
}
