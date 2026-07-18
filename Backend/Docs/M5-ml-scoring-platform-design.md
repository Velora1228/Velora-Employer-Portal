# M5 — ML Scoring Platform

M5 evolves scoring from a single inline heuristic into a production model
platform — registry, serving, shadow evaluation, offline training, and
monitoring — **without shipping a predictive model**. That restraint is the
central design decision, not a shortcut.

## The reframing (why no trained model ships in M5)

A supervised model needs labels; Velora's labels are repayment outcomes that only
mature over 3–12 months, and the first advances were approved in M4. So M5 builds
everything a trained model needs and keeps the **heuristic as the serving
champion**. When M6's labels mature, activating a real model is a *registration*,
not a rewrite — every path (train → register → shadow → promote → serve → explain
→ monitor → roll back) is already built and exercised, today, via a
heuristic-distilled scorecard.

## Architecture

The M4 seam — `scoring_service.score(features, model_version=...)` — grows into a
dispatch over **providers**, one per model kind:

| Kind | Provider | Artifact |
|------|----------|----------|
| `heuristic` | `HeuristicProvider` (v0, unchanged) | none (code) |
| `trained_global` | `ScorecardProvider` | JSON scorecard |
| `trained_calibrated` | `CalibratedProvider` (wraps a base) | JSON `{base, calibration}` |

The engine is untouched beyond resolving the active model by scope and firing
shadow scoring; the corrected sequence, snapshot, and decision flow are the same.

### Key decisions

- **Artifacts are JSON scorecards, never pickles.** `{intercept, weights}` (+
  optional `calibration`). No arbitrary-code deserialization, models are auditable
  and diffable, explanations are exact (contribution = weight × value), and
  **serving stays dependency-free** — the offline trainer is pure Python too, so
  the project gains no ML runtime dependency.
- **Single active model per scope, guaranteed in the database.** A partial unique
  index (`WHERE status='active'`, keyed by `company_id` or a global sentinel)
  backs the registry's transactional promote; "one active" is not a convention.
- **`model_versions` writes are grant + RLS-gated to super_admin.** Reads stay open
  (scoring must resolve the active model); writes require `is_super` — defense in
  depth behind the `model:manage` permission.
- **Shadow scoring never affects a decision.** Challengers score the same frozen
  vectors as the champion and are persisted for comparison; any challenger failure
  is swallowed. A broken candidate model cannot break a real assessment.
- **Feature library versioning.** `feature_library` pins the scorecard feature set
  and offers `recompute_from_raw`, so training, serving, and skew detection all
  reference the same features; a change is a caught version bump, not silent drift.
- **Per-company model scope.** The registry resolves a company's own active model
  before the global one, so future per-tenant calibration needs no new plumbing.

## Components

| Area | Files |
|------|-------|
| Providers | `Services/Scoring/{base,heuristic,scorecard,calibrated}.py`, `scoring_service.py` (dispatch) |
| Registry | `Services/model_registry.py` |
| Artifacts | `Services/artifact_store.py` |
| Features | `Services/feature_library.py` |
| Shadow | `Services/shadow_service.py`, `Db/models/scoring.py` (`model_scores`) |
| Training | `Services/Training/pipeline.py` (distillation, pure-Python logistic fit) |
| Monitoring | `Services/skew_service.py` (recompute skew + PSI drift) |
| API | `Api/V1/Models.py`, request-scoped endpoints in `Api/V1/Requests.py` |

## Database (migrations 0007, 0008)

- **0007:** partial unique active index; `model_change` audit label; app-role
  write grant + RLS write-guard on `model_versions`.
- **0008:** `model_scores` table (tenant-scoped, RLS-isolated, append-only grants)
  for champion + shadow scores.

## API

- `GET/POST /api/v1/models`, `GET /models/active`, `GET /models/{id}`,
  `POST /models/{id}/promote|retire` — registry (`model:read` / `model:manage`).
- `GET /models/{id}/score-drift?split_at=` — PSI drift.
- `GET /requests/{id}/model-scores` — champion vs challenger comparison.
- `GET /requests/{id}/feature-skew` — recompute-from-raw skew check.

## Security invariants (tested)

- Model management is super_admin-only at the permission layer **and** the RLS
  layer; reads limited to `model:read` (compliance/super).
- Protected characteristics can never be model inputs: `feature_service` excludes
  them, `feature_library.validate_scorecard` rejects any scorecard weighting them,
  and the trainer validates before registering.
- Shadow/model-comparison and monitoring reads are tenant-isolated by RLS.

## Testing (51 new; 207 total, all green)

Provider dispatch + heuristic parity; registry lifecycle + single-active + scope;
models API + RBAC; artifact store (roundtrip, path-traversal); scorecard math +
exact contributions; feature-library golden schema + recompute parity; trained
serving end-to-end through the engine; shadow isolation (+ broken-challenger
safety); the distillation trainer (determinism, monitor-exclusion, fit quality);
calibration (identity/shift/dispatch); skew detection; and PSI drift.

## Deferred to M6 (why)

- **Repayment-outcome / label capture** — the real training target; only then does
  the distillation scaffold give way to a model fit on actual repayment behavior.
- **Continuous learning** — scheduled retraining, automated challenger promotion
  gated on live metrics, calibration fit against outcomes.
- **Portfolio analytics & notifications.**

Until then the platform serves the heuristic champion, records challenger
evidence, and monitors skew/drift — ready to promote a real model the day the
data supports it.
