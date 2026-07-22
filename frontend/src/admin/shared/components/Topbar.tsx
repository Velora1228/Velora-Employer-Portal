"use client";

import { useState } from "react";
import { Menu, Sun, Moon, LogOut, ChevronDown } from "lucide-react";
import { useThemeController } from "../theme/useThemeController";
import { useAuth } from "../auth/AuthProvider";
import s from "./Topbar.module.css";

function initials(email: string): string {
  const name = email.split("@")[0] ?? email;
  return name.slice(0, 2).toUpperCase();
}

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const { user, logout } = useAuth();
  const { resolvedTheme, setTheme } = useThemeController();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className={s.topbar}>
      <button className={s.iconBtn} onClick={onMenu} aria-label="Open navigation">
        <Menu aria-hidden />
      </button>

      <div className={s.spacer} />

      <button
        className={s.iconBtn}
        onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
        aria-label={resolvedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
      >
        {resolvedTheme === "dark" ? <Sun aria-hidden /> : <Moon aria-hidden />}
      </button>

      <div className={s.userWrap}>
        <button
          className={s.user}
          onClick={() => setMenuOpen((o) => !o)}
          aria-expanded={menuOpen}
          aria-haspopup="menu"
        >
          <span className={s.avatar} aria-hidden>
            {user ? initials(user.email) : "··"}
          </span>
          <span className={s.userText}>
            <span className={s.userEmail}>{user?.email ?? "—"}</span>
            <span className={s.userRole}>Super-admin</span>
          </span>
          <ChevronDown className={s.chevron} aria-hidden />
        </button>

        {menuOpen && (
          <div className={s.menu} role="menu">
            <button className={s.menuItem} role="menuitem" onClick={() => logout()}>
              <LogOut aria-hidden strokeWidth={2} />
              Sign out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
