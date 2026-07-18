"""Heuristic v0 provider — the transparent baseline that stays champion until
real repayment labels mature (M6). Behaviorally identical to the M4 inline
scorer; the logic moved here unchanged, and now also emits structured
per-feature contributions alongside the human-readable reasons.
"""
from typing import Any, Dict, List

from App.Core.enums import ModelKind
from App.Db.models import ModelVersion
from App.Services.Scoring.base import ScoreResult, ScoringProvider, clamp

_BASE_PROB = 0.90


class HeuristicProvider(ScoringProvider):
    kind = ModelKind.HEURISTIC

    def score(self, feature_vector: Dict[str, Any],
              model_version: ModelVersion) -> ScoreResult:
        prob = _BASE_PROB
        reasons: List[str] = []
        contribs: List[Dict[str, Any]] = [
            {"feature": "intercept", "value": None, "contribution": _BASE_PROB}
        ]

        def adjust(feature: str, value: Any, delta: float, reason: str) -> None:
            nonlocal prob
            prob += delta
            reasons.append(reason)
            contribs.append({"feature": feature, "value": value, "contribution": delta})

        if feature_vector.get("notice"):
            adjust("notice", True, -0.40, "employee is serving notice")
        horizon = feature_vector.get("employment_horizon_months")
        if horizon is not None and horizon < 12:
            adjust("employment_horizon_months", horizon, -0.10,
                   "short employment horizon (<12 months)")
        if feature_vector.get("probation"):
            adjust("probation", True, -0.15, "employee is on probation")

        tenure = feature_vector.get("tenure_months")
        if tenure is not None:
            if tenure < 6:
                adjust("tenure_months", tenure, -0.10, "low tenure (<6 months)")
            elif tenure >= 24:
                adjust("tenure_months", tenure, +0.05, "long tenure (>=24 months)")

        dedn = feature_vector.get("existing_deduction_ratio")
        if dedn is not None:
            if dedn > 0.35:
                adjust("existing_deduction_ratio", dedn, -0.20,
                       "high existing deduction load (>35% of net)")
            elif dedn > 0.20:
                adjust("existing_deduction_ratio", dedn, -0.10,
                       "elevated existing deduction load (>20% of net)")

        ratio = feature_vector.get("advance_to_net_ratio")
        if ratio is not None:
            if ratio > 1.0:
                adjust("advance_to_net_ratio", ratio, -0.20,
                       "advance exceeds one month of net salary")
            elif ratio > 0.5:
                adjust("advance_to_net_ratio", ratio, -0.10,
                       "advance exceeds half of monthly net salary")

        if (feature_vector.get("active_advance_count") or 0) > 0:
            adjust("active_advance_count", feature_vector.get("active_advance_count"),
                   -0.10, "has an active outstanding advance")

        if feature_vector.get("employment_type") in ("contract", "part_time"):
            adjust("employment_type", feature_vector.get("employment_type"), -0.05,
                   "non-permanent employment type")

        default_rate = feature_vector.get("employer_historical_default_rate")
        if default_rate:
            penalty = clamp(float(default_rate), 0.0, 0.10)
            if penalty > 0:
                adjust("employer_historical_default_rate", default_rate, -penalty,
                       "employer has elevated historical default rate")

        prob = clamp(prob, 0.02, 0.99)
        risk = clamp(1.0 - prob, 0.0, 1.0)

        # Confidence reflects data completeness, not the probability itself.
        confidence = 0.85
        if feature_vector.get("net_salary") is None:
            confidence -= 0.35
            reasons.append("no salary data reduces confidence")
        if tenure is None:
            confidence -= 0.15
        confidence = clamp(confidence, 0.10, 0.95)

        return ScoreResult(
            probability_of_repayment=round(prob, 4),
            risk_score=round(risk, 4),
            confidence=round(confidence, 4),
            model_version_id=model_version.id,
            model_version_label=model_version.version_label,
            reasons=reasons,
            feature_contributions=contribs,
        )
