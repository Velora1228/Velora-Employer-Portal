/* Humanize a raw backend identifier (snake_case metric / alert key) for display
   to administrators. Known short acronyms are upper-cased; the first token is
   sentence-cased; numbers are preserved. Examples:
     "auc" -> "AUC"   ·   "delinquency_spike" -> "Delinquency spike"
     "dpd_30_59_rate" -> "DPD 30 59 rate"   ·   "trainable_ratio" -> "Trainable ratio" */

const ACRONYMS = new Set(["auc", "dpd", "psi", "roc", "ks", "mae", "rmse", "id", "api", "ml"]);

export function humanizeKey(raw: string): string {
  const tokens = raw.trim().split(/[_\s]+/).filter(Boolean);
  if (tokens.length === 0) return raw;
  return tokens
    .map((t, i) => {
      if (ACRONYMS.has(t.toLowerCase())) return t.toUpperCase();
      if (/^\d+$/.test(t)) return t;
      return i === 0 ? t.charAt(0).toUpperCase() + t.slice(1) : t;
    })
    .join(" ");
}
