"""The versioned feature library.

``feature_service`` computes the decision-time feature vector; this module is the
*contract* around it — the canonical, versioned list of features a trained model
may consume, a raw-recompute entry point (used by the trainer and by skew
detection), and a scorecard validator. Pinning the schema here means train and
serve provably reference the same features, and a change to the feature set is a
deliberate, test-caught version bump — not a silent drift.

The scorecard-usable features are the numeric/boolean subset of the vector.
Categorical fields (employment_type, employer flag) are deliberately excluded
until an encoding is versioned. Protected characteristics can never appear —
enforced here again as defense-in-depth on top of ``feature_service``.
"""
from typing import Any, Dict, List

from App.Core.errors import ValidationError
from App.Services import feature_service
from App.Services.feature_service import FEATURE_LIB_VERSION, MONITOR_FIELDS

# The numeric/boolean features a linear scorecard may weight, at this lib version.
SCORECARD_FEATURES: List[str] = [
    "tenure_months",
    "net_salary",
    "gross_salary",
    "employment_horizon_months",
    "advance_to_net_ratio",
    "existing_deduction_ratio",
    "active_advance_count",
    "employer_historical_default_rate",
    "probation",  # bool -> 0/1
    "notice",     # bool -> 0/1
]


def recompute_from_raw(**kwargs) -> feature_service.FeatureBundle:
    """Re-derive the feature bundle from raw entities. Single source of truth for
    the trainer (build a dataset) and skew detection (diff against a snapshot)."""
    return feature_service.assemble_features(**kwargs)


def validate_scorecard(scorecard: Dict[str, Any]) -> None:
    """A scorecard must weight only known, non-protected features."""
    if not isinstance(scorecard, dict):
        raise ValidationError("scorecard must be an object")
    weights = scorecard.get("weights", {})
    if not isinstance(weights, dict):
        raise ValidationError("scorecard.weights must be an object")
    unknown = set(weights.keys()) - set(SCORECARD_FEATURES)
    if unknown:
        raise ValidationError("scorecard weights reference unknown features: %s"
                              % sorted(unknown))
    leaked = set(weights.keys()) & MONITOR_FIELDS
    if leaked:
        raise ValidationError("scorecard weights reference protected features: %s"
                              % sorted(leaked))


def numify(value: Any) -> Any:
    """Coerce a feature value to a float for linear scoring; None if unusable."""
    if value is None:
        return None
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    return None  # categorical/string features are not scorecard inputs
