"""Default company policy template (backend doc §7, plus risk thresholds).

Lives in code rather than as a seeded DB row because ``policy_rules`` is
tenant-scoped and no company exists at bootstrap. M3 (company onboarding) writes
this as version 1 of a new company's ``policy_rules``. Kept here so the canonical
default is version-controlled and reviewable in one place.
"""

DEFAULT_POLICY = {
    "max_advance_amount": 50000,
    "max_advance_pct_of_salary": 0.5,
    "min_tenure_months": 6,
    "max_repayment_period_months": 6,
    "max_deduction_pct_of_disposable_income": 0.3,
    "max_concurrent_advances": 1,
    "department_restrictions": {"mode": "deny", "list": ["contractor-only-dept"]},
    "role_restrictions": {"mode": "allow", "list": ["*"]},
    "approval_hierarchy": {
        "auto_recommend_threshold_risk": "LOW",
        "requires_finance_signoff_above_amount": 25000,
    },
    "manual_override": {
        "allowed_roles": ["finance_officer", "company_admin"],
        "requires_reason": True,
    },
    # Config-not-code: risk thresholds + approval tuning live in policy, so tuning
    # is a config change, not a deploy. Consumed by the engine in M4.
    "risk_classification_thresholds": {
        # probability_of_repayment cutoffs -> classification
        "low_min": 0.85,
        "medium_min": 0.70,
        "high_min": 0.50,
        # below high_min => very_high
    },
    "approval_config": {
        "recommend_approve_min_amount_pct": 0.9,
        "manual_review_below_confidence": 0.6,
    },
}
