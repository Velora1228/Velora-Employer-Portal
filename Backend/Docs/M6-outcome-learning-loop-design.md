# M6 — Outcome Learning Loop & Portfolio Intelligence

> **Status: DELIVERED.** All six phases implemented, tested, and green
> (`270 passed`). Migrations `0009`–`0013` round-trip. Two deliberate,
> test-validated deviations from the plan below are recorded in
> **§9 Implementation notes**: (a) one migration per phase rather than two
> bundled; (b) the promotion gate is scoped to *loop-trained* models
> (dataset-trained), leaving externally-registered scorecards and the heuristic
> operator-attested — which delivers the invariant for the learning loop without
> breaking any merged M5 behaviour.

M6 closes the loop the platform was built for. M4 made decisions; M5 built the ML
platform but shipped no trained model because **labels didn't exist yet**. M6
turns real repayment behaviour into immutable, versioned labels, feeds them
through reproducible training datasets into gated model promotion, and — in the
same domain — gives employers production-grade portfolio intelligence and gives
the platform outcome-based model monitoring.

This is a *data-and-truth* milestone. The ML machinery (registry, providers,
shadow scoring, calibration interface, PSI/skew) already exists and is exercised.
M6 supplies the missing input (labels) and the missing output (intelligence), and
fixes one latent correctness bug on the way (obligations that never settle).

---

## 0. Design pillars (carried from M1–M5)

- **Immutability of the audit-critical record.** Cash movements and labels are
  append-only ledgers/snapshots, never in-place mutation. Everything is
  reconstructable *as of* any past date.
- **Config-not-code, versioned.** Label definitions are a versioned chain like
  `policy_rules`. Changing "what counts as default" is a governed, audited event.
- **Deterministic, explicit time.** No schedulers, no daemons. Every time-driven
  process (`delinquency`, `label generation`) takes an explicit `as_of` and is
  idempotent. A cron can call it later; correctness never depends on wall-clock.
- **Tenant isolation stays structural (RLS).** New tenant tables get RLS +
  append-only grants (the 0008 pattern). Global modelling artifacts stay
  non-RLS like `model_versions`.
- **Explainability & auditability end to end.** Every label carries its
  definition version and evidence; every dataset is content-hashed and
  re-derivable; every promotion is backed by an immutable evaluation report.
- **Separation of duties.** Employer portfolio insight and platform model
  performance are different audiences with different permissions.
- **Serving stays dependency-free; trainer/metrics stay pure-Python.** No new
  runtime dependency (AUC/KS/Brier/Platt are implemented directly).

---

## 1. The loop

```
 request → recommendation (predicted PoR → model_scores) → human decision → advance
    │                                                                          │
    │   ┌──────────────────────────────────────────────────────────────────────┘
    │   ▼
    │  [P1] repayment_events  (append-only cash ledger)
    │         └─ projects → repayment_records (schedule status)
    │         └─ settles   → financial_obligations (balance ↓, close)   ← fixes affordability bug
    │  [P2] delinquency_service.recompute(as_of)
    │         └─ advance_delinquency (DPD, state)  +  delinquency_transitions (roll history, append-only)
    │  [P3] label_service.generate(as_of, def_ver)
    │         └─ outcome_labels (immutable snapshots: good/bad/indeterminate/censored)
    │              keyed by label_definitions (versioned, config-not-code)
    │  [P4] dataset_service.build(...)
    │         └─ training_datasets (+members): content-hashed, out-of-time split
    │              └─ Training/pipeline (label target) → shadow model
    │  [P5] performance_service: model_scores ⨝ outcome_labels (out-of-time)
    │         └─ AUC/KS/Brier/calibration → model_evaluations (immutable) → GATED promote
    │         └─ Training/calibration: fit Platt (a,b) → calibrated shadow
    │  [P5+] monitoring_service.evaluate_thresholds(as_of) → outcome_alerts → notifier seam
    └─ [P6] portfolio_service (employer, tenant-scoped, MONITOR-excluded): exposure,
             delinquency buckets, vintage curves, roll rates, trends, early-warning
```

---

## 2. What already exists vs. what M6 adds

| Concern | Today | M6 |
|---|---|---|
| Repayment schedule | `repayment_records` created on decision, never updated | cash ledger `repayment_events` projects status; schedule becomes derived |
| Obligation balance | created `active`, **never decremented/closed** (latent bug) | settled from the ledger; closes when repaid/written-off |
| Delinquency / default | none | `advance_delinquency` + `delinquency_transitions`, deterministic `as_of` |
| Labels | none (trainer distills heuristic's own output) | immutable, versioned `outcome_labels` |
| Dataset | live `load_training_snapshots` + cosmetic string ref | immutable `training_datasets` manifest, OOT split, content hash |
| Training target | heuristic (placeholder) | real labels; heuristic path kept as documented cold-start |
| Promotion gate | manual, distillation MAE | manual **+ mandatory out-of-time `model_evaluations` report** |
| Calibration | identity (a=1,b=0) | Platt (a,b) fit from labels |
| Model performance | PSI/skew only | AUC/KS/Gini/Brier/ECE, reliability, champion-challenger, decision-quality |
| Employer analytics | none | full portfolio intelligence suite |
| Outcome alerting | none | threshold monitoring → `outcome_alerts` → `notifier` |

---

## 3. Phases

Each phase is independently testable and validated (tests green) before the next.
P1→P5 are sequential (each consumes the prior's output). **P6 depends only on
P1–P2** and may be built alongside once settlement lands.

### Phase 1 — Settlement & the repayment ledger

**Goal.** A single source of truth for cash movement; schedule + obligation
become derived projections; the affordability loop is finally correct.

**New table `repayment_events`** (tenant-scoped, RLS, append-only: GRANT
SELECT, INSERT).

| column | type | notes |
|---|---|---|
| id | uuid pk | |
| company_id | uuid FK companies | RLS key |
| recommendation_id | uuid FK recommendations | the advance; indexed |
| repayment_record_id | uuid FK repayment_records NULL | targeted installment, else allocated |
| event_type | enum `repayment_event_type` | payment_posted / payment_reversed / waiver / write_off / adjustment |
| amount | numeric(14,2) | always ≥ 0; direction from type |
| effective_date | date | **business date** the money moved (drives point-in-time) |
| reverses_event_id | uuid FK repayment_events NULL | for payment_reversed |
| source | enum `data_source` | payroll / self_reported / … (reused) |
| note | text NULL | |
| actor_user_id | uuid NULL | who recorded it |
| created_at / updated_at | timestamptz | Timestamps mixin |

`effective_date` (business) is deliberately distinct from `created_at` (system):
labels reconstruct state *as of* a business date, immune to when the row was keyed.

**Projection rules (deterministic).**
- Payments allocate to the **earliest unpaid installment** unless
  `repayment_record_id` is set. Net paid = Σ payment_posted − Σ payment_reversed.
- Per installment: `paid` when net ≥ `amount_due`; `partially_paid` when
  `0 < net < due`; `waived` when a waiver covers it. (`missed` is owned by P2 —
  it's time-driven, not cash-driven.)
- `financial_obligations.outstanding_balance = original − net_paid − waived −
  written_off`; `status → closed` when balance ≤ 0 or written-off.
  **This is the affordability fix** — repeat borrowers now amortize correctly.

**Service `settlement_service.py`**
```
post_payment(db, principal, recommendation_id, amount, effective_date,
             installment_number=None, source=None, note=None) -> RepaymentEvent
reverse_payment(db, principal, event_id, reason) -> RepaymentEvent
waive(db, principal, recommendation_id, amount|installment_number, reason)
write_off(db, principal, recommendation_id, reason)          # loss decision
_reproject(db, recommendation_id)  # recompute schedule + obligation from ledger
ledger(db, principal, recommendation_id) -> list[RepaymentEvent]
```
All tenant-scoped, idempotent re-projection (pure function of the ledger),
audited (`AuditAction.UPDATE`; write-off/waiver as elevated events).

**API `Api/V1/Repayments.py`** (prefix `/advances`)
- `POST /advances/{rec_id}/payments` — `REPAYMENT_RECORD`
- `POST /advances/{rec_id}/payments/{event_id}/reverse` — `REPAYMENT_RECORD`
- `POST /advances/{rec_id}/waive` — `REPAYMENT_ADJUST`
- `POST /advances/{rec_id}/write-off` — `REPAYMENT_ADJUST`
- `GET  /advances/{rec_id}/repayments` — schedule + derived status (`REQUEST_READ`)
- `GET  /advances/{rec_id}/ledger` — raw event ledger (`REQUEST_READ`)

**Tests.** projection (payment→paid/partial), obligation close → affordability
sees reduced balance (regression on the M4 bug), ledger append-only (UPDATE/DELETE
denied by grant), reversal, waiver/write-off, RBAC + RLS isolation.

---

### Phase 2 — Delinquency & default tracking

**Goal.** Deterministic, point-in-time DPD/default state and a roll history for
analytics — the raw material for both labels and portfolio intelligence.

**New table `advance_delinquency`** (tenant-scoped, RLS; GRANT SELECT, INSERT,
UPDATE — it's a per-advance upserted projection). One row per `recommendation_id`.

| column | type | notes |
|---|---|---|
| recommendation_id | uuid unique FK | the advance |
| as_of | date | last recompute date |
| days_past_due | int | from oldest unpaid past-due installment |
| delinquency_state | enum `delinquency_state` | current / dpd_1_29 / dpd_30_59 / dpd_60_89 / dpd_90_plus / defaulted / settled / written_off |
| outstanding_amount | numeric(14,2) | |
| oldest_unpaid_due_date | date NULL | |
| missed_installments | int | |
| first_payment_default | bool | first installment missed at term+grace (FPD) |
| entered_default_at | date NULL | sticky once set (absorbing until settle/write-off) |
| settled_at | date NULL | |

**New table `delinquency_transitions`** (tenant-scoped, RLS, append-only). Emitted
only when state actually changes → drives roll-rate matrices and audit.
`{recommendation_id, as_of, from_state, to_state, days_past_due, created_at}`.

**Service `delinquency_service.py`**
```
recompute(db, as_of, *, company_id=None, recommendation_id=None) -> RecomputeSummary
state_for(db, recommendation_id) -> AdvanceDelinquency
```
- Iterates open advances (obligation not closed/written-off). From the P1
  projection derives DPD vs `as_of`, bucket, missed count, FPD.
- Also stamps genuinely past-due unpaid installments `missed` (the time-driven
  half of the schedule projection).
- Default threshold read from the **active label definition** (single source of
  truth for "default"). `entered_default_at` set once (absorbing).
- Appends a transition row only on change → **idempotent** for a given `as_of`.

**API `Api/V1/Ops.py`** (super_admin `OPS_RUN`) — deterministic time control:
- `POST /ops/delinquency/recompute` `{as_of, company_id?}`
- `GET  /advances/{rec_id}/delinquency` (`REQUEST_READ`)

**Tests.** DPD bucketing, `as_of` determinism + idempotency (re-run = no new
transitions), default marking (sticky), FPD detection, missed-installment
projection, RLS isolation.

---

### Phase 3 — Label generation (immutable, versioned)

**Goal.** Freeze the *outcome* the way M5 froze the *features*: reproducible,
governed, evidence-bearing labels.

**New table `label_definitions`** (GLOBAL, non-RLS like `model_versions`;
versioned chain, one active via partial unique index).

| column | type | notes |
|---|---|---|
| id | uuid pk | |
| version | int unique | monotonic chain |
| is_active | bool | partial unique `WHERE is_active` → one active |
| config_json | jsonb | see below |
| notes | text | |
| created_by / created_at | | |

`config_json` (seeded v1 via `Core/label_defaults.py`):
```json
{
  "default_dpd_threshold": 90,
  "grace_days": 5,
  "maturation_months": 6,
  "good_rule": "settled_within_grace",
  "write_off_is_bad": true,
  "waiver_treatment": "exclude",
  "indeterminate_policy": "mature_but_open_partial"
}
```

**New table `outcome_labels`** (tenant-scoped, RLS, immutable append-only). One
snapshot per `(recommendation_id, label_definition_id, as_of)`.

| column | type | notes |
|---|---|---|
| recommendation_id | uuid FK | indexed |
| label_definition_id | uuid FK label_definitions | |
| label_definition_version | int | denormalized for audit |
| outcome | enum `outcome_label` | good / bad / indeterminate / censored |
| is_mature | bool | mature = terminal state or ≥ maturation window |
| as_of | date | observation date this label reflects |
| matured_at | date NULL | when outcome became determinate |
| observed_dpd | int NULL | evidence |
| recovery_ratio | numeric(6,4) NULL | net repaid / disbursed |
| reason | text | human-readable ("defaulted: 90 DPD on 2026-05-01") |
| provenance_json | jsonb | settlement/delinquency state, events_through date |

**Snapshot semantics.** Labels evolve as advances mature (censored @ month 2 →
good @ month 6). Each generation inserts a new immutable snapshot *only if the
outcome changed* since the last one for that `(recommendation, definition)`. Full
history is retained and auditable; training reads the **latest mature** label.

**Outcome derivation** (from P1/P2 state, per active definition):
- written_off **or** DPD ≥ threshold (defaulted) → **bad**
- obligation closed by payment, never defaulted → **good**
- waiver-only closure → per `waiver_treatment` (exclude/indeterminate)
- not mature, no terminal state → **censored** (kept, excluded from training)
- mature but ambiguous (open partial past window) → **indeterminate**

**Selection.** Only *funded* advances (`human_decision ∈ {approved, modified}`)
have repayment outcomes. Rejected requests carry **no** label — recorded as an
explicit modelling limitation (selection bias). Reject/counterfactual inference is
**out of scope** for M6 (see §7).

**Service `label_service.py`**
```
generate(db, as_of, *, definition_version=None, company_id=None) -> GenerateSummary
history(db, principal, recommendation_id) -> list[OutcomeLabel]
coverage(db, as_of, *, definition_version=None) -> CoverageReport  # good/bad/censored/indeterminate counts
publish_definition(db, principal, config) -> LabelDefinition       # new active version
```

**API** — labels/definitions under `Api/V1/Outcomes.py`; generation via `Ops.py`:
- `POST /ops/labels/generate` `{as_of, definition_version?}` — `OPS_RUN`
- `GET  /labels/{rec_id}` — history (`OUTCOME_READ`)
- `GET  /labels/coverage?as_of=` — (`OUTCOME_READ`)
- `GET  /label-definitions`, `POST /label-definitions` — `LABEL_MANAGE`

**Tests.** definition versioning (one active), each outcome path, immutability,
maturation transition (censored→mature snapshot appended), coverage counts,
funded-only selection, RLS isolation.

---

### Phase 4 — Dataset versioning & training on labels

**Goal.** Every trained model is reproducible from a content-hashed, immutable
manifest with an out-of-time split.

**New table `training_datasets`** (GLOBAL, immutable once sealed).

| column | type | notes |
|---|---|---|
| id | uuid pk | |
| dataset_label | text unique | |
| feature_lib_version | text | asserted single version |
| label_definition_id / version | | which labels |
| filter_spec_json | jsonb | date range, min maturity, scope=global |
| split_strategy | text | `out_of_time` |
| split_at | date | decisions < split_at → train; ≥ → validation |
| n_total / n_train / n_validation / n_good / n_bad | int | |
| class_balance | numeric | bad-rate |
| content_hash | text | sha256 over sorted `(rec_id, outcome, split)` |
| status | text | draft → sealed |
| created_by / created_at | | |

**New table `training_dataset_members`** (GLOBAL, immutable). Freezes exactly
which rows, which feature snapshot, which label:
`{dataset_id, recommendation_id, split, label_outcome, label_id FK,
feature_snapshot_id FK recommendation_features}`.

**Service `dataset_service.py`**
```
build(db, principal, *, label_definition_version, split_at,
      from_date=None, to_date=None, min_class_count=...) -> TrainingDataset
get(db, dataset_id) -> (TrainingDataset, members summary)
```
- Joins `recommendation_features` ⨝ latest **mature** `outcome_labels`
  (good/bad only), assigns split by decision date vs `split_at`, computes counts,
  class balance, content hash, seals.
- **Guardrails:** refuse when either class < `min_class_count`; surface imbalance.

**Modify `Services/Training/pipeline.py`**
- `load_training_dataset(db, dataset_id)` (replaces live `load_training_snapshots`
  for the labeled path; the live loader stays for the documented cold-start).
- `_label_targets(members)` — target = 1.0 good / 0.0 bad (replaces
  `_heuristic_targets`, which is retained and documented as the cold-start
  fallback when matured labels are insufficient).
- `train_on_labels(db, principal, dataset_id, *, version_label=None)` — fits the
  existing pure-Python logistic scorecard on the **train** split with **class
  weighting** (bad events are rare), registers a **shadow** model with
  `training_data_snapshot_ref = "dataset:{id}"` and real metrics.
- **Minimum-label gate**: below the class threshold it refuses and the heuristic
  stays champion — no pretend model.

**API `Api/V1/Outcomes.py`**
- `POST /datasets` `{label_definition_version, split_at, from_date?, to_date?}` — `DATASET_MANAGE`
- `GET  /datasets`, `GET /datasets/{id}` — `OUTCOME_READ`
- `POST /models/train` `{dataset_id, kind, version_label?}` — `TRAINING_RUN` (→ shadow)

**Tests.** manifest reproducibility (identical inputs → identical hash), OOT split
correctness, class-count gate, train-on-labels produces a valid scorecard,
min-label gate refuses, `training_data_snapshot_ref` points at a real dataset.

---

### Phase 5 — Outcome monitoring, model performance & gated promotion

**Goal.** Turn predicted-vs-realized into rigorous, out-of-time model performance;
make promotion earn its keep; fit calibration; watch outcomes over time.

**Service `performance_service.py`** (pure-Python metrics)
```
evaluate_model(db, model_version_id, dataset_id) -> Metrics
    # predictions: existing model_scores where present, else score the frozen
    # validation vectors on demand via scoring_service; realized: outcome_labels
    # Metrics: AUC, Gini, KS, Brier, log-loss, ECE, reliability bins,
    #          confusion @ policy threshold — computed on the VALIDATION split
champion_challenger(db, dataset_id, challenger_id) -> ComparisonReport
decision_quality(db, window) -> DecisionQualityReport
    # approval rate, override rate, and whether overrides out/under-performed the
    # engine on realized outcomes (uses override_flag ⨝ labels) — human oversight
calibration_report(db, model_version_id, dataset_id) -> ReliabilityTable
```

**New table `model_evaluations`** (GLOBAL, immutable) — the mandatory report that
**gates promotion of trained models**.

| column | type | notes |
|---|---|---|
| id | uuid pk | |
| model_version_id | uuid FK | evaluated challenger |
| dataset_id | uuid FK | out-of-time basis |
| baseline_model_version_id | uuid FK NULL | champion compared against |
| metrics_json | jsonb | AUC/KS/Brier/ECE/… + per-bin calibration |
| comparison_json | jsonb | Δ vs baseline |
| verdict | text | beats_champion / inconclusive / worse |
| passed_gate | bool | |
| created_by / created_at | | |

**Promotion gate.** `model_registry.promote_model` gains one rule: promoting a
**trained** model requires an existing `model_evaluations` row with
`passed_gate = true` for that version (heuristic exempt). The invariant lives in
the registry (the lifecycle authority), not the API — so it's a hard guarantee.
The audit record references the evaluation id.

**Calibration fit `Services/Training/calibration.py`**
```
fit_platt(db, principal, base_model_version_id, dataset_id) -> ModelVersion
    # fit (a,b) in logit space on validation labels → artifact {base, calibration}
    # register a trained_calibrated SHADOW (activates M5's CalibratedProvider)
```

**Outcome monitoring `Services/monitoring_service.py`** + **`outcome_alerts`**
table (tenant-scoped, RLS, append-only).
```
evaluate_thresholds(db, as_of, *, company_id=None) -> list[Alert]
    # deterministic checks: portfolio default rate, delinquency roll-rate spike,
    # first-payment-default spike, model calibration ECE, PSI drift (reuse
    # skew_service.psi), label-coverage low. Persists findings; emits via notifier.
```
No new delivery infra — findings persist to `outcome_alerts` and route through the
existing `notifier.py` seam. Triggered by an ops endpoint (cron later).

**API** (`Outcomes.py` reads restricted to `OUTCOME_READ` = compliance/super;
mutating evaluate/calibrate = `TRAINING_RUN`; alerts eval via `Ops.py`)
- `POST /models/{id}/evaluate` `{dataset_id}` → `model_evaluations`
- `GET  /models/{id}/performance`, `GET /models/{id}/evaluations`
- `GET  /datasets/{id}/champion-challenger?challenger=`
- `POST /models/{id}/calibrate` `{dataset_id}` → calibrated shadow
- `GET  /analytics/decision-quality?window=`
- `POST /ops/monitoring/evaluate` `{as_of}`, `GET /alerts`

**Tests.** metric correctness on hand-computed fixtures (AUC/Brier/ECE),
champion-challenger, calibration fit improves ECE, **promotion blocked without a
passing evaluation**, decision-quality override analytics, monitoring thresholds
fire, alerts append-only.

---

### Phase 6 — Employer portfolio intelligence

**Goal.** Production-grade, tenant-scoped, **MONITOR-excluded** portfolio insight.
Depends only on P1–P2 (+ P3 for realized default rates); buildable in parallel.

**Service `portfolio_service.py`** — all read-only, deterministic, RLS-confined;
computed from ledger/schedule/delinquency/labels. **Never selects
`employee_monitor_attributes`** (asserted by test, mirroring the existing
monitor-exclusion test). Every endpoint takes `as_of`.

```
summary(db, as_of)              # outstanding exposure, active advances, employees
                                # with advances, disbursed total, avg advance,
                                # on-time rate, default rate, write-off rate
delinquency_buckets(db, as_of)  # counts + balances per DPD bucket
vintage_analysis(db)            # cohort by disbursement month → cumulative
                                # default/delinquency curves (vintage curves)
roll_rates(db, from_as_of, to_as_of)   # DPD state-transition matrix (from
                                       # delinquency_transitions)
trends(db, window)              # time series: default rate, delinquency, volume
concentration(db)               # exposure by department / employment_type
                                # (non-protected dims only), largest exposures
early_warning(db, as_of)        # first-payment-default rate, rising-DPD signals
repayment_performance(db)       # on-time %, avg days-to-pay, partial incidence
```

**API `Api/V1/Portfolio.py`** (`PORTFOLIO_READ` = hr_manager, finance_officer,
company_admin; compliance may also read). `GET /portfolio/{summary, delinquency,
vintage, roll-rates, trends, concentration, early-warning, repayment-performance}`.

**Performance note.** M6 computes analytics on demand (correctness first). A
materialized `portfolio_snapshots` roll-up is a natural later optimization if
tenant volume warrants it — deferred, not designed out (the service boundary makes
it a drop-in).

**Tests.** summary math, bucket counts, vintage curve, roll-rate matrix,
**monitor-exclusion** (no protected columns touched), RLS isolation across
tenants, RBAC.

---

## 4. File-level implementation plan

### New files

**DB models**
- `App/Db/models/outcomes.py` — `RepaymentEvent`, `AdvanceDelinquency`,
  `DelinquencyTransition`, `OutcomeLabel`, `OutcomeAlert`.
- `App/Db/models/modeling.py` — `LabelDefinition`, `TrainingDataset`,
  `TrainingDatasetMember`, `ModelEvaluation` (global modelling artifacts).

**Config**
- `App/Core/label_defaults.py` — seeded default label definition (v1).

**Services**
- `App/Services/settlement_service.py` (P1)
- `App/Services/delinquency_service.py` (P2)
- `App/Services/label_service.py` (P3)
- `App/Services/dataset_service.py` (P4)
- `App/Services/performance_service.py` (P5)
- `App/Services/monitoring_service.py` (P5)
- `App/Services/portfolio_service.py` (P6)
- `App/Services/Training/calibration.py` (P5)

**Schemas**
- `App/Schemas/repayment.py`, `outcome.py`, `dataset.py`, `performance.py`,
  `portfolio.py`.

**API routers**
- `App/Api/V1/Repayments.py` (P1)
- `App/Api/V1/Ops.py` (P2/P3/P5 — as_of triggers, super_admin)
- `App/Api/V1/Outcomes.py` (P3/P4/P5 — labels, datasets, performance)
- `App/Api/V1/Portfolio.py` (P6)

**Migrations**
- `Alembic/versions/0009_outcome_settlement_delinquency.py` — enums
  (`repayment_event_type`, `delinquency_state`) + `repayment_events`,
  `advance_delinquency`, `delinquency_transitions`; RLS + grants.
- `Alembic/versions/0010_labels_datasets_eval.py` — enum (`outcome_label`) +
  `label_definitions` (+seed v1), `outcome_labels`, `training_datasets`,
  `training_dataset_members`, `model_evaluations`, `outcome_alerts`; RLS for
  tenant tables, non-RLS for global; grants.
  (FK order respected: `label_definitions` created before `outcome_labels`.)

**Docs**
- `Docs/M6-outcome-learning-loop-design.md` (this file).

**Tests** (~30 new files, one per capability listed per-phase above), plus
`Tests/test_migrations_roundtrip.py` extended.

### Modified files

- `App/Core/enums.py` — add `RepaymentEventType`, `DelinquencyState`,
  `OutcomeLabel`; register in `PG_ENUMS`.
- `App/Core/rbac.py` — add permissions + role map (constants, no migration):
  `REPAYMENT_RECORD`, `REPAYMENT_ADJUST`, `PORTFOLIO_READ`, `OUTCOME_READ`,
  `LABEL_MANAGE`, `DATASET_MANAGE`, `TRAINING_RUN`, `OPS_RUN`.
- `App/Db/models/__init__.py` — register new models on `Base.metadata`.
- `App/Services/Training/pipeline.py` — dataset loader, label target, class
  weighting, min-label gate, real `training_data_snapshot_ref`.
- `App/Services/model_registry.py` — promotion gate: trained models require a
  passing `model_evaluations` row.
- `App/Api/V1/Router.py` — mount `Repayments`, `Ops`, `Outcomes`, `Portfolio`.
- `Tests/conftest.py` — `_clean` resets new **global** tables
  (`label_definitions` → seeded v1, `training_datasets`,
  `training_dataset_members`, `model_evaluations`); tenant tables covered by the
  companies-CASCADE truncate.

### Permission → role map (additions)

| Permission | employee | hr_manager | finance_officer | company_admin | compliance | super |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| REPAYMENT_RECORD | | | ✓ | ✓ | | ✓ |
| REPAYMENT_ADJUST | | | | ✓ | | ✓ |
| PORTFOLIO_READ | | ✓ | ✓ | ✓ | ✓ | ✓ |
| OUTCOME_READ | | | | | ✓ | ✓ |
| LABEL_MANAGE / DATASET_MANAGE / TRAINING_RUN / OPS_RUN | | | | | | ✓ |

---

## 5. Migrations & RLS detail

- **Head is 0008** → new revisions `0009`, `0010`; both round-trip (asserted).
- **Tenant tables** (`repayment_events`, `advance_delinquency`,
  `delinquency_transitions`, `outcome_labels`, `outcome_alerts`) follow the 0008
  pattern: `ENABLE`/`FORCE ROW LEVEL SECURITY`, `tenant_isolation` policy
  (`company_id = current_setting(...) OR is_super`), `WITH CHECK` on writes.
  - Append-only (`repayment_events`, `delinquency_transitions`, `outcome_labels`,
    `outcome_alerts`): **GRANT SELECT, INSERT** only.
  - Projection (`advance_delinquency`): **GRANT SELECT, INSERT, UPDATE** (upsert).
- **Global modelling tables** (`label_definitions`, `training_datasets`,
  `training_dataset_members`, `model_evaluations`): non-RLS like `model_versions`;
  writes are super_admin operations at the service/permission layer.
- **New PG enums** are append-only on disk — created in these migrations, never
  reordered/renamed later without a migration.
- **Seed:** `label_definitions` v1 from `label_defaults.py` in 0010 (analogous to
  the heuristic seed in 0004).

---

## 6. Cross-cutting guarantees

- **Auditability.** Every settlement, waiver, write-off, decision-quality view,
  label definition publish, dataset build, model evaluation, and promotion writes
  an audit event or is itself an immutable record. Labels and datasets are
  re-derivable from primitives.
- **Explainability.** Labels carry human-readable `reason` + `provenance_json`;
  datasets carry `content_hash` + frozen members; evaluations carry per-bin
  calibration. "Why is this a default / in this training set / promoted?" is
  always answerable.
- **Tenant isolation.** Portfolio and label reads are RLS-confined; the trainer
  and global performance views run as super_admin explicitly. A portfolio query
  can never see another tenant or any protected attribute (tested).
- **Determinism.** `as_of` everywhere time matters; idempotent recompute/generate;
  pure-Python metrics and fit. No hidden async.
- **No new runtime dependency.** Serving stays dependency-free; metrics/fit are
  implemented directly.

---

## 7. Explicitly deferred (with rationale)

- **Automated retraining/label cron.** Mechanics are built and human-gated;
  scheduling is deferred until label volume justifies it and a scheduler exists.
  `as_of` design makes wiring a cron later a no-op change.
- **Reject / counterfactual inference.** Rejected requests have no observed
  outcome (selection bias). Modelling around it (reject inference) is a research
  effort, not M6; the bias is documented and labels are funded-only.
- **Materialized `portfolio_snapshots`.** On-demand computation is correct;
  pre-aggregation is a later scale optimization behind the same service boundary.
- **Bureau/bank outcome enrichment.** Outcomes here are internal repayment
  behaviour; external enrichment is a separate data-source milestone.

---

## 8. Validation gates (per phase, before proceeding)

1. **P1** — full suite green incl. the affordability-regression test proving the
   obligation now settles.
2. **P2** — determinism/idempotency of `recompute(as_of)`; roll history correct.
3. **P3** — label immutability + versioning + maturation transitions.
4. **P4** — dataset reproducibility (hash) + OOT split + gates.
5. **P5** — metric correctness on fixtures + promotion gate enforced.
6. **P6** — portfolio math + monitor-exclusion + RLS isolation.

Each phase merges only when its tests and the full existing suite are green,
matching the M1–M5 cadence (branch per milestone, `--no-ff` merge, tag
`m6-complete`).

---

## 9. Implementation notes (as-built)

Two deviations from the plan above, both deliberate and test-validated:

1. **Migration granularity.** The plan bundled the schema into two migrations
   (`0009`, `0010`). As-built there is **one migration per phase** — `0009`
   repayment_events, `0010` delinquency, `0011` labels, `0012` datasets, `0013`
   evaluations+alerts. This keeps each phase independently reviewable and
   round-trippable and matches the "validate each phase before the next" cadence.
   A purely mechanical change; no schema differences.

2. **Promotion-gate scope (narrowed).** The plan said "promoting a *trained* model
   requires a passing evaluation." As-built the gate fires only for **loop-trained
   models** — trained/calibrated from a sealed Velora dataset
   (`training_data_snapshot_ref = "dataset:…"`). Externally-registered scorecards
   (operator-supplied artifact, no Velora dataset) and the heuristic are exempt.
   Rationale discovered in implementation: a blanket gate would (a) break the
   legitimate M5 "register external scorecard → promote" path (there may be no
   dataset to evaluate against, exactly the early-M6 reality), and (b) force
   pure registry-lifecycle tests to fabricate datasets. The narrowed rule still
   makes it a **hard, DB-authority guarantee** that a model produced by the
   learning loop cannot reach production without beating the champion on
   out-of-time labels — which is the invariant that matters — while leaving
   operator-attested promotion unchanged. Enforced in
   `model_registry.promote_model` (`_is_loop_trained`).

Everything else shipped as specified: append-only ledgers + trigger/grant
enforcement, cadence-independent default facts, immutable versioned labels,
content-hashed OOT datasets, pure-Python metrics + supervised trainer with a
min-per-class gate, Platt calibration, immutable evaluations, deterministic
monitoring → append-only alerts, and monitor-excluded tenant-scoped portfolio
analytics. Test count: **270 passed** (M5 baseline 207 → +63 for M6).

### Delivered surface

- **Migrations:** `0009`–`0013` (all round-trip base↔head).
- **New tables:** `repayment_events`, `advance_delinquency`,
  `delinquency_transitions`, `outcome_labels`, `label_definitions`,
  `training_datasets`, `training_dataset_members`, `model_evaluations`,
  `outcome_alerts`.
- **New services:** `settlement_service`, `delinquency_service`, `label_service`,
  `dataset_service`, `performance_service`, `monitoring_service`,
  `portfolio_service`, `metrics`, `Training/calibration`; extended
  `Training/pipeline` and `model_registry`.
- **New routers:** `Repayments`, `Ops`, `Outcomes`, `Portfolio`; extended
  `Models`.
- **New permissions:** `repayment:record`, `repayment:adjust`, `ops:run`,
  `portfolio:read`, `outcome:read`, `label:manage`, `dataset:manage`,
  `training:run`.

### Deferred (unchanged from §7)

Automated retrain/label cron; reject/counterfactual inference; materialized
portfolio snapshots; external bureau enrichment. Each sits behind a stable seam
(explicit `as_of`, service boundaries) so it is a later drop-in, not a rewrite.
