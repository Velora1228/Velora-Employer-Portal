"""Default outcome-label definition (M6 Phase 3).

The label definition is the config-not-code answer to "what counts as a good/bad
repayment outcome?". It is a versioned, platform-global chain (like a model
version, not tenant policy): a modelling decision applied uniformly so labels are
comparable across tenants. Version 1 is seeded from here in migration 0011.

Fields:
* ``default_dpd_threshold`` — worst-ever days-past-due at/above which an advance is
  a *bad* outcome (a default). Flows into the delinquency recompute so the two
  agree by construction.
* ``grace_days`` — tolerance applied to on-time settlement.
* ``maturation_months`` — how long after the decision an *open* advance must age
  before its (still non-terminal) outcome is treated as observed rather than
  censored.
* ``write_off_is_bad`` — treat a write-off as a bad outcome.
* ``waiver_treatment`` — how a waiver-only closure is labelled (``exclude`` =>
  indeterminate, kept out of training).
"""

DEFAULT_LABEL_DEFINITION = {
    "default_dpd_threshold": 90,
    "grace_days": 5,
    "maturation_months": 6,
    "good_rule": "settled_within_grace",
    "write_off_is_bad": True,
    "waiver_treatment": "exclude",
    "indeterminate_policy": "mature_but_open",
}
