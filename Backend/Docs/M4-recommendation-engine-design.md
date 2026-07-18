# M4 — Assessment & Decision

M4 turns the data foundation of M1–M3 into Velora's actual product: it takes a
salary-advance request, assesses it, and lets a human act on the recommendation.
It is the milestone where the central feature loop closes — a request is scored,
a reviewer decides, an obligation is created, and the *next* request's
affordability check can see that in-flight advance.

No new tables were required: M1 already defined the full request/recommendation
schema (`salary_advance_requests`, `recommendations`, `recommendation_features`,
`repayment_records`, `financial_obligations`, `policy_rules`, `model_versions`)
and the review-queue index. M4 is the logic that fills them.

## Scope
1. **Company onboarding + policy provisioning** (the missing prerequisite).
2. **Request intake.**
3. **Feature extraction** (the frozen decision-time snapshot).
4. **Scoring interface + heuristic v0** (the M5 seam).
5. **The recommendation engine.**
6. **Human decision / override** → obligation creation + repayment schedule.
7. **Read APIs** for requests and recommendations.

## Architecture decisions honored / made

- **Corrected engine sequence (locked M1 decision #3).** The order is
  **eligibility → score → horizon cap → affordability(FINAL period) → amount →
  approval class**. Affordability is computed against the *horizon-capped* period,
  never the originally requested one — the source-spec bug where a period
  shortened for employment horizon still had affordability computed on the longer
  period. `test_engine_sequence` is the regression guard (4500, not 9000).
- **Frozen feature snapshot (locked M1 decision #2).** Every recommendation
  writes a `recommendation_features` row: the exact model-input vector, engine
  arithmetic inputs, the policy snapshot, per-field provenance, the feature-lib
  version, and `monitor_excluded_asserted`. This is what makes a past decision
  reproducible and enables later train/serve-skew detection.
- **Heuristic v0 behind the scoring interface (locked M1 decision #4).**
  `scoring_service.score()` is the stable contract; v0 is a deterministic,
  explainable heuristic registered as the active `heuristic` model version. M5
  swaps the body + registers a new `model_versions` row — nothing else in the
  engine changes. Every score references a real model version.
- **Config-not-code.** Risk-classification thresholds and approval tuning live in
  `policy_rules` JSON, so tuning a tenant is a policy publish, not a deploy.
- **Immutable policy versioning.** Policies are an append-only version chain: one
  active row + superseded history. A recommendation pins the exact version active
  at decision time, so rule changes never rewrite past decisions.

### New decisions surfaced during the build (approved)
- **Scope through the human decision.** An engine whose recommendation nobody can
  act on is a dead end; M4 includes approve / modify / reject / override so the
  lifecycle and the `source_recommendation_id` affordability loop actually close.
- **Minimal company + policy provisioning.** `policy_rules` was never written by
  any code (M3 was assumed to, but didn't). Since `recommendations.policy_rules_id`
  is a RESTRICT FK, the engine cannot run without it. super_admin `POST /companies`
  now mints a tenant and atomically seeds `DEFAULT_POLICY` as version 1.
- **Advance count vs. deduction load (correctness fix).** `max_concurrent_advances`
  counts only prior *Velora* advances (`prior_advance` obligations); *all* active
  obligations (EMIs, company loans) still reduce affordability capacity. Conflating
  the two wrongly blocked anyone with an ordinary EMI.
- **v0 feature inputs are payroll/HR/obligation only.** No banking/credit-bureau
  data — those require consent-gated external ingestion (§6/§7), out of M4 scope.
- **Synchronous assessment.** `POST /requests` runs the engine in the same
  transaction; the request + recommendation + snapshot commit atomically or not at
  all. No queue infrastructure for v0.

## Components

| Layer | File | Responsibility |
|------|------|----------------|
| Provisioning | `Services/company_service.py`, `Services/policy_service.py` | Onboard tenants; provision/read/publish immutable policy versions |
| Intake / decision | `Services/request_service.py` | Create requests; owner-scoped reads; the human decision + obligation/repayment materialization |
| Features | `Services/feature_service.py` | Pure feature assembly + the `[MONITOR]` exclusion assertion |
| Scoring | `Services/scoring_service.py` | The `score()` interface + heuristic v0 |
| Engine | `Services/engine_service.py` | Orchestrates the corrected sequence; writes recommendation + snapshot |
| API | `Api/V1/Companies.py`, `Policies.py`, `Requests.py` | HTTP surface |

## API

- `POST /api/v1/companies` (`company:manage`, super_admin) → mint tenant + policy v1.
- `GET /api/v1/policy` (`policy:read`) · `POST /api/v1/policy` (`policy:manage`, publish new version).
- `POST /api/v1/requests` (`request:create`) → create + assess (atomic).
- `GET /api/v1/requests` (`request:read`, queue/own, status filter, keyset page).
- `GET /api/v1/requests/{id}` · `GET /api/v1/requests/{id}/recommendation`.
- `POST /api/v1/requests/{id}/decision` (`request:decide`, finance_officer) → approve/modify/reject.

## Security invariants (blockers, all tested)
- **Tenant isolation** on requests & recommendations (RLS; cross-tenant read/decide → 404).
- **Ownership** — a bare `employee` may create only for themselves and read only their own request/recommendation.
- **Decide gate** — only `request:decide` (finance_officer/super_admin); overrides additionally gated by the policy's `manual_override.allowed_roles`.
- **`[MONITOR]` quarantine** — the engine path never reads protected characteristics; the snapshot asserts exclusion even when a monitor row exists (`test_monitor_exclusion_engine`).

## Testing (49 new; 156 total, all green)
Provisioning & versioning; intake ownership/validation; feature math + monitor
exclusion; heuristic determinism/direction/confidence; engine eligibility,
the horizon-before-affordability sequence, affordability & caps, the frozen
snapshot; the decision workflow (approve/modify/reject/override, obligation +
schedule); the in-flight-advance affordability loop end-to-end; and the HTTP
surface with RBAC, tenant isolation, and keyset pagination.

## Deferred (why)
- **M5 — ML `/score` service:** model-registry promotion (shadow→active→retired),
  calibration, and train/serve-skew detection off the frozen snapshots; a trained
  model once repayment labels mature (3–12 months).
- **M6 — repayment outcomes & labels:** actual settlement tracking (paid/missed)
  feeding the training set; portfolio analytics; notifications.
- **Cross-cutting:** consent-gated banking/bureau ingestion if in product scope;
  observability/ops hardening.
