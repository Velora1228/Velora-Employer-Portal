"use client";

import { RefreshCw, AlertTriangle } from "lucide-react";
import { usePortal } from "@/components/providers/PortalProvider";
import { relativeTime, shortDate } from "@/lib/format";
import { InfoTip } from "@/components/ui/InfoTip";
import t from "./Topbar.module.css";

export function FreshnessIndicator() {
  const { data, now, tenant, asOf } = usePortal();
  const { last_recomputed_at, stale } = data.freshness;

  return (
    <span className={t.fresh} data-stale={stale || undefined}>
      {stale ? <AlertTriangle aria-hidden /> : <RefreshCw aria-hidden />}
      <span className={t.freshText}>
        As of <span className={t.freshStrong}>{shortDate(asOf, tenant.locale)}</span>
        {" · "}
        {stale ? "recomputed" : "updated"}{" "}
        {relativeTime(last_recomputed_at, now, tenant.locale)}
      </span>
      <InfoTip
        placement="bottom"
        label="Delinquency & outcome figures are computed as of this business date; last recomputed at the time shown. Outstanding exposure and disbursement update live."
      />
    </span>
  );
}
