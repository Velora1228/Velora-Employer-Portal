"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Search, ArrowRight, type LucideIcon } from "lucide-react";
import { EMPLOYEE_NAV } from "@/lib/employee/nav";
import { useEmployee } from "@/components/providers/EmployeeProvider";
import s from "./shell.module.css";

interface Cmd { id: string; label: string; hint?: string; icon: LucideIcon; href: string; group: string }

export function EmployeeCommandPalette() {
  const router = useRouter();
  const { employee, cmdkOpen, setCmdkOpen } = useEmployee();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  // Global ⌘K / Ctrl+K to open.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdkOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setCmdkOpen]);

  useEffect(() => {
    if (cmdkOpen) { setQuery(""); setActive(0); requestAnimationFrame(() => inputRef.current?.focus()); }
  }, [cmdkOpen]);

  const commands = useMemo<Cmd[]>(() => {
    const caps = employee.capabilities;
    const list: Cmd[] = [];
    for (const g of EMPLOYEE_NAV) {
      for (const i of g.items) {
        if (i.requires && !caps[i.requires]) continue;
        list.push({ id: i.id, label: i.label, hint: i.hint, icon: i.icon, href: i.href, group: "Go to" });
      }
    }
    return list;
  }, [employee.capabilities]);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands;
    return commands.filter((c) => c.label.toLowerCase().includes(q) || c.hint?.toLowerCase().includes(q));
  }, [commands, query]);

  useEffect(() => { if (active >= results.length) setActive(0); }, [results, active]);

  if (!cmdkOpen) return null;

  const go = (href: string) => { setCmdkOpen(false); router.push(href); };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, results.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === "Enter") { e.preventDefault(); const r = results[active]; if (r) go(r.href); }
    else if (e.key === "Escape") { e.preventDefault(); setCmdkOpen(false); }
  };

  return (
    <div className={s.cmdkBackdrop} onMouseDown={(e) => { if (e.target === e.currentTarget) setCmdkOpen(false); }}>
      <div className={s.cmdk} role="dialog" aria-modal="true" aria-label="Search" onKeyDown={onKeyDown}>
        <div className={s.cmdkSearch}>
          <Search aria-hidden />
          <input
            ref={inputRef}
            className={s.cmdkInput}
            placeholder="Search the portal…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            role="combobox"
            aria-expanded
            aria-controls="emp-cmdk-list"
            aria-activedescendant={results[active] ? `emp-cmdk-${results[active].id}` : undefined}
          />
        </div>
        <div className={s.cmdkList} id="emp-cmdk-list" role="listbox">
          {results.length === 0 && <div className={s.cmdkEmpty}>No matches for “{query}”.</div>}
          {results.length > 0 && <p className={s.cmdkGroupLabel}>Go to</p>}
          {results.map((r, i) => {
            const Icon = r.icon;
            return (
              <button
                key={r.id}
                id={`emp-cmdk-${r.id}`}
                role="option"
                aria-selected={i === active}
                data-active={i === active}
                className={s.cmdkItem}
                onMouseMove={() => setActive(i)}
                onClick={() => go(r.href)}
              >
                <Icon aria-hidden strokeWidth={2} />
                {r.label}
                <ArrowRight className={s.cmdkItemHint} aria-hidden />
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
