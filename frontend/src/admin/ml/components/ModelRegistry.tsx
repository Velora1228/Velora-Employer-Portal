"use client";

import { useState } from "react";
import { humanizeKey } from "@/admin/shared";
import { useModels, type ModelVersion } from "../api";
import s from "./ModelRegistry.module.css";

const KIND_LABEL: Record<ModelVersion["model_kind"], string> = {
  heuristic: "Heuristic",
  trained_global: "Trained · global",
  trained_calibrated: "Trained · calibrated",
};
const STATUS_LABEL: Record<ModelVersion["status"], string> = {
  active: "Active",
  shadow: "Shadow",
  retired: "Retired",
};

function fmtDate(iso: string | null): string {
  return iso
    ? new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" })
    : "—";
}

function Detail({ m }: { m: ModelVersion }) {
  const metrics = m.metrics_json && Object.keys(m.metrics_json).length > 0 ? m.metrics_json : null;
  return (
    <div className={s.detail}>
      <div className={s.detailHead}>
        <h3 className={s.detailTitle}>{m.version_label}</h3>
        <span className={s.badge} data-status={m.status}>{STATUS_LABEL[m.status]}</span>
      </div>
      <dl className={s.pairs}>
        <div className={s.pair}><dt>Kind</dt><dd>{KIND_LABEL[m.model_kind]}</dd></div>
        <div className={s.pair}><dt>Scope</dt><dd>{m.company_id ? "Company-specific" : "Global (all companies)"}</dd></div>
        <div className={s.pair}><dt>Feature library</dt><dd>{m.feature_lib_version ?? "—"}</dd></div>
        <div className={s.pair}><dt>Trained</dt><dd>{fmtDate(m.trained_at)}</dd></div>
        <div className={s.pair}><dt>Registered</dt><dd>{fmtDate(m.created_at)}</dd></div>
        <div className={s.pair}><dt>Training data</dt><dd className={s.mono}>{m.training_data_snapshot_ref ?? "—"}</dd></div>
        <div className={s.pair}><dt>Artifact</dt><dd className={s.mono}>{m.artifact_uri ?? "—"}</dd></div>
      </dl>

      <p className={s.sectionLabel}>Metrics</p>
      {metrics ? (
        <dl className={s.metrics}>
          {Object.entries(metrics).map(([k, v]) => (
            <div className={s.metric} key={k}>
              <dt>{humanizeKey(k)}</dt>
              <dd className={s.mono}>{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className={s.emptyLine}>No metrics recorded for this version.</p>
      )}
    </div>
  );
}

export function ModelRegistry() {
  const { data, isLoading, isError, refetch } = useModels();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  if (isLoading) return <p className={s.state}>Loading model registry…</p>;
  if (isError) {
    return (
      <p className={s.error} role="alert">
        Couldn’t load the model registry.{" "}
        <button className={s.retry} onClick={() => refetch()}>Try again</button>
      </p>
    );
  }

  const models = data ?? [];
  if (models.length === 0) return <p className={s.state}>No model versions registered yet.</p>;

  // Default selection: the active model if present, else the first row.
  const selected =
    models.find((m) => m.id === selectedId) ??
    models.find((m) => m.status === "active") ??
    models[0];

  return (
    <div className={s.layout}>
      <div className={s.listPane}>
        <ul className={s.list} role="listbox" aria-label="Model versions">
          {models.map((m) => (
            <li key={m.id}>
              <button
                className={s.rowBtn}
                role="option"
                aria-selected={m.id === selected.id}
                data-selected={m.id === selected.id || undefined}
                onClick={() => setSelectedId(m.id)}
              >
                <span className={s.rowMain}>
                  <span className={s.rowLabel}>{m.version_label}</span>
                  <span className={s.rowSub}>{KIND_LABEL[m.model_kind]} · {fmtDate(m.created_at)}</span>
                </span>
                <span className={s.badge} data-status={m.status}>{STATUS_LABEL[m.status]}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
      <div className={s.detailPane}>
        <Detail m={selected} />
      </div>
    </div>
  );
}
