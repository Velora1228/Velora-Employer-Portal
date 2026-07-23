"use client";

/* ============================================================================
   Operational home — the lightweight composition surface that ships in Slice 0
   and grows as modules expose summary components. It owns NO domain logic; it
   composes app-level tiles (session, system health) plus module summaries.

   Composition is STATIC (no runtime registry, per our decision): each future
   module's summary is a plain import from its public barrel, e.g.
       import { CompaniesSummary } from "@/admin/companies";
   and rendered in the grid below. Slice 1 adds the first such tile.
   ========================================================================== */

import Link from "next/link";
import { useAuth, useHealth } from "@/shared";
import { ADMIN_NAV, PageHeader } from "@/admin/shared";
import { CompaniesSummary } from "@/admin/companies";
import { UsersSummary } from "@/admin/users";
import { MlSummary } from "@/admin/ml";
import { OperationsSummary } from "@/admin/operations";
import s from "./home.module.css";

function HealthTile() {
  const { data, isLoading, isError } = useHealth();
  const rows: { label: string; state: "ok" | "down" | "unknown" }[] = [
    { label: "API", state: isError ? "down" : (data?.api ?? "unknown") },
    { label: "Database", state: isError ? "unknown" : (data?.db ?? "unknown") },
  ];
  return (
    <section className={s.tile} aria-labelledby="health-h">
      <h2 id="health-h" className={s.tileHead}>System health</h2>
      {isLoading ? (
        <p className={s.muted}>Checking…</p>
      ) : (
        <ul className={s.statusList}>
          {rows.map((r) => (
            <li key={r.label} className={s.statusRow}>
              <span className={s.dot} data-state={r.state} aria-hidden />
              <span className={s.statusLabel}>{r.label}</span>
              <span className={s.statusValue} data-state={r.state}>
                {r.state === "ok" ? "Operational" : r.state === "down" ? "Unavailable" : "Unknown"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function SessionTile() {
  const { user } = useAuth();
  return (
    <section className={s.tile} aria-labelledby="session-h">
      <h2 id="session-h" className={s.tileHead}>Your session</h2>
      <dl className={s.defs}>
        <div className={s.defRow}>
          <dt className={s.dt}>Signed in as</dt>
          <dd className={s.dd}>{user?.email ?? "—"}</dd>
        </div>
        <div className={s.defRow}>
          <dt className={s.dt}>Access</dt>
          <dd className={s.dd}>Platform super-admin</dd>
        </div>
        <div className={s.defRow}>
          <dt className={s.dt}>Permissions</dt>
          <dd className={s.dd}>{user?.permissions.length ?? 0} granted</dd>
        </div>
      </dl>
    </section>
  );
}

export default function AdminOverviewPage() {
  const { user } = useAuth();
  const modules = ADMIN_NAV.filter((n) => n.id !== "overview");

  return (
    <div className={s.page}>
      <PageHeader
        title="Overview"
        lead={`Welcome back${user ? `, ${user.email.split("@")[0]}` : ""}. Platform operations at a glance.`}
      />

      {/* App-level summary tiles. Module summaries (Companies, Users, …) get
          composed into this grid as each slice lands. */}
      {/* Module summaries + app-level tiles, composed via static barrel imports.
          Health-forward order: the "does anything need attention?" signals lead,
          then the entities, then session. Each summary is module-owned and
          reuses that module's existing query — this page only assembles them. */}
      <div className={s.grid}>
        <OperationsSummary />
        <CompaniesSummary />
        <UsersSummary />
        <MlSummary />
        <HealthTile />
        <SessionTile />
      </div>

      <section className={s.modulesWrap} aria-labelledby="modules-h">
        <h2 id="modules-h" className={s.sectionHead}>Console areas</h2>
        <div className={s.modules}>
          {modules.map((m) => {
            const Icon = m.icon;
            const body = (
              <>
                <span className={s.modIcon} aria-hidden><Icon strokeWidth={2} /></span>
                <span className={s.modText}>
                  <span className={s.modLabel}>{m.label}</span>
                  <span className={s.modHint}>{m.hint}</span>
                </span>
                {m.reserved && <span className={s.modSoon}>Soon</span>}
              </>
            );
            return m.reserved ? (
              <div key={m.id} className={`${s.mod} ${s.modReserved}`} aria-disabled="true">
                {body}
              </div>
            ) : (
              <Link key={m.id} href={m.href} className={s.mod}>
                {body}
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}
