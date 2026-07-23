"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, UserCog, SlidersHorizontal, LifeBuoy, LogOut } from "lucide-react";
import { useAuth } from "@/shared";
import { usePortal } from "@/components/providers/PortalProvider";
import { ROLE_LABELS } from "@/lib/permissions";
import { useDismiss } from "@/lib/useDismiss";
import { StatusPill } from "@/components/ui/StatusPill";
import c from "./controls.module.css";
import t from "./Topbar.module.css";

function initials(name: string): string {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");
}

export function UserMenu() {
  const { viewer } = usePortal();
  const { logout } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const ref = useDismiss<HTMLDivElement>(open, () => setOpen(false));

  const onSignOut = async () => {
    setSigningOut(true);
    try {
      await logout();
    } finally {
      // Whether or not the network call succeeds, the session is cleared
      // client-side; land on the login screen. (RequireEmployer would also
      // bounce an anonymous session here, but redirect explicitly for speed.)
      router.replace("/login");
    }
  };

  return (
    <div className={c.pop} ref={ref}>
      <button
        className={c.ctrl}
        data-open={open || undefined}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <span className={t.avatar} aria-hidden>{initials(viewer.name)}</span>
        <span className={`${t.userName} ${t.hideSm}`}>{viewer.name}</span>
        <ChevronDown className={c.chevron} aria-hidden />
      </button>
      {open && (
        <div className={`${c.panel} ${c.panelEnd}`} role="menu" aria-label="Account">
          <div className={t.userMeta}>
            <span className={t.userMetaName}>{viewer.name}</span>
            <span className={t.userMetaMail}>{viewer.email}</span>
            <span className={t.userMetaRole}>
              <StatusPill tone="brand" dot>{ROLE_LABELS[viewer.role]}</StatusPill>
            </span>
          </div>
          <div className={c.divider} />
          <button className={c.menuItem} role="menuitem"><UserCog aria-hidden />Account</button>
          <button className={c.menuItem} role="menuitem"><SlidersHorizontal aria-hidden />Preferences</button>
          <button className={c.menuItem} role="menuitem"><LifeBuoy aria-hidden />Help &amp; support</button>
          <div className={c.divider} />
          <button className={c.menuItem} role="menuitem" data-danger="true" onClick={onSignOut} disabled={signingOut}>
            <LogOut aria-hidden />{signingOut ? "Signing out…" : "Sign out"}
          </button>
        </div>
      )}
    </div>
  );
}
