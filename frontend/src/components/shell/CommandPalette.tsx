"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Search, Users, Inbox, Landmark, ScrollText, History, CornerDownLeft, ArrowUpDown,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { NAV } from "@/lib/nav";
import { can, canAny, type Permission } from "@/lib/permissions";
import { usePortal } from "@/components/providers/PortalProvider";
import s from "./CommandPalette.module.css";

type Kind = "Go to" | "Employees" | "Requests" | "Advances" | "Policy" | "Audit";

interface Cmd {
  id: string;
  title: string;
  sub?: string;
  kind: Kind;
  icon: LucideIcon;
  href: string;
  keywords: string;
  permission?: Permission;
}

export function CommandPalette() {
  const router = useRouter();
  const { cmdkOpen, setCmdkOpen, viewer, data } = usePortal();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  /* Global ⌘K / Ctrl+K */
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdkOpen(!cmdkOpen);
      }
      if (e.key === "Escape" && cmdkOpen) setCmdkOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [cmdkOpen, setCmdkOpen]);

  useEffect(() => {
    if (cmdkOpen) {
      setQuery("");
      setActive(0);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [cmdkOpen]);

  /* Build a permission-gated index from nav + live records */
  const index = useMemo<Cmd[]>(() => {
    const cmds: Cmd[] = [];
    for (const g of NAV) {
      for (const i of g.items) {
        if (i.reserved || !canAny(viewer, i.permissions)) continue;
        cmds.push({ id: `nav-${i.id}`, title: i.label, sub: i.hint, kind: "Go to", icon: i.icon, href: i.href, keywords: `${i.label} ${i.hint ?? ""}` });
      }
    }
    const seenEmp = new Set<string>();
    const pushEmp = (name: string, ext: string, dept?: string) => {
      if (seenEmp.has(ext) || !can(viewer, "employee:read")) return;
      seenEmp.add(ext);
      cmds.push({ id: `emp-${ext}`, title: name, sub: `${ext}${dept ? ` · ${dept}` : ""}`, kind: "Employees", icon: Users, href: "/roster", keywords: `${name} ${ext} ${dept ?? ""}`, permission: "employee:read" });
    };
    data.attention.forEach((a) => pushEmp(a.employee_name, a.employee_external_id, a.department));
    data.exceptions.forEach((e) => pushEmp(e.employee_name, e.employee_external_id));
    data.pendingApprovals.forEach((p) => pushEmp(p.employee_name, p.employee_external_id, p.department));

    if (can(viewer, "request:read")) {
      data.pendingApprovals.forEach((p) =>
        cmds.push({ id: `req-${p.request_id}`, title: `Request ${p.request_id}`, sub: `${p.employee_name} · ${p.department}`, kind: "Requests", icon: Inbox, href: "/pipeline", keywords: `${p.request_id} ${p.employee_name} request` }));
    }
    if (can(viewer, "request:read")) {
      data.exceptions.forEach((e) =>
        cmds.push({ id: `adv-${e.recommendation_id}`, title: `Advance ${e.recommendation_id}`, sub: `${e.employee_name} · ${e.days_past_due} DPD`, kind: "Advances", icon: Landmark, href: "/advances", keywords: `${e.recommendation_id} ${e.employee_name} advance` }));
    }
    if (can(viewer, "policy:read")) {
      cmds.push({ id: "policy", title: "Advance policy", sub: "Active version & history", kind: "Policy", icon: ScrollText, href: "/policy", keywords: "policy configuration limits" });
    }
    if (can(viewer, "audit:read")) {
      cmds.push({ id: "audit", title: "Audit log", sub: "Immutable before/after trail", kind: "Audit", icon: History, href: "/audit", keywords: "audit log history trail" });
    }
    return cmds;
  }, [viewer, data]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return index;
    return index.filter((c) => c.keywords.toLowerCase().includes(q));
  }, [index, query]);

  const groups = useMemo(() => {
    const order: Kind[] = ["Go to", "Employees", "Requests", "Advances", "Policy", "Audit"];
    const map = new Map<Kind, Cmd[]>();
    for (const c of filtered) {
      if (!map.has(c.kind)) map.set(c.kind, []);
      map.get(c.kind)!.push(c);
    }
    return order.filter((k) => map.has(k)).map((k) => ({ kind: k, items: map.get(k)! }));
  }, [filtered]);

  const flat = useMemo(() => groups.flatMap((g) => g.items), [groups]);

  const select = (cmd: Cmd | undefined) => {
    if (!cmd) return;
    setCmdkOpen(false);
    router.push(cmd.href);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, flat.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === "Enter") { e.preventDefault(); select(flat[active]); }
  };

  useEffect(() => {
    const el = listRef.current?.querySelector<HTMLElement>(`[data-idx="${active}"]`);
    el?.scrollIntoView({ block: "nearest" });
  }, [active]);

  if (!cmdkOpen) return null;

  let idx = -1;
  return (
    <div className={s.backdrop} onClick={() => setCmdkOpen(false)}>
      <div
        className={s.dialog}
        role="dialog"
        aria-modal="true"
        aria-label="Search the portal"
        onClick={(e) => e.stopPropagation()}
      >
        <div className={s.searchRow}>
          <Search aria-hidden strokeWidth={2} />
          <input
            ref={inputRef}
            className={s.input}
            placeholder="Search employees, requests, advances, policy…"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setActive(0); }}
            onKeyDown={onKeyDown}
            role="combobox"
            aria-expanded="true"
            aria-controls="cmdk-list"
            aria-autocomplete="list"
          />
          <span className={s.escHint}>ESC</span>
        </div>

        <div className={s.results} id="cmdk-list" role="listbox" ref={listRef}>
          {flat.length === 0 ? (
            <p className={s.empty}>No matches for “{query}”.</p>
          ) : (
            groups.map((g) => (
              <div key={g.kind}>
                <p className={s.groupLabel}>{g.kind}</p>
                {g.items.map((cmd) => {
                  idx += 1;
                  const i = idx;
                  const Icon = cmd.icon;
                  return (
                    <button
                      key={cmd.id}
                      className={s.result}
                      data-idx={i}
                      data-active={i === active || undefined}
                      role="option"
                      aria-selected={i === active}
                      onMouseMove={() => setActive(i)}
                      onClick={() => select(cmd)}
                    >
                      <Icon aria-hidden strokeWidth={2} />
                      <span className={s.resultMain}>
                        <span className={s.resultTitle}>{cmd.title}</span>
                        {cmd.sub && <span className={s.resultSub}>{cmd.sub}</span>}
                      </span>
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>

        <div className={s.footer}>
          <span><kbd><ArrowUpDown size={11} style={{ display: "inline", verticalAlign: "-1px" }} /></kbd>navigate</span>
          <span><kbd><CornerDownLeft size={11} style={{ display: "inline", verticalAlign: "-1px" }} /></kbd>open</span>
          <span style={{ marginLeft: "auto" }}>Results respect your role’s permissions</span>
        </div>
      </div>
    </div>
  );
}
