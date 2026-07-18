"""Trained-model provider: a JSON linear scorecard.

The artifact is ``{intercept, weights: {feature: w}, calibrated?}`` — no pickle,
so it is auditable and safe to load. Scoring is a logistic of the linear score,
and every feature's contribution (weight x value) is exact, giving free,
faithful explanations. Missing features contribute nothing and lower confidence.

This is the path a real trained model serves through once M6's repayment labels
mature; today it also serves the heuristic-distilled baseline (Phase 4) so the
whole pipeline runs end-to-end before any predictive model exists.
"""
import math
from typing import Any, Dict, List, Optional, Tuple

from App.Core.enums import ModelKind
from App.Core.errors import ScoringUnavailable
from App.Db.models import ModelVersion
from App.Services import artifact_store, feature_library
from App.Services.Scoring.base import ScoreResult, ScoringProvider, clamp


def linear_score(card: Dict[str, Any],
                 feature_vector: Dict[str, Any]) -> Tuple[float, List[Dict[str, Any]], float]:
    """The shared linear kernel: returns (logit z, per-feature contributions,
    feature coverage). Reused by both the scorecard and calibrated providers."""
    intercept = float(card.get("intercept", 0.0))
    weights: Dict[str, float] = card.get("weights", {})
    z = intercept
    contribs: List[Dict[str, Any]] = [
        {"feature": "intercept", "value": None, "contribution": round(intercept, 6)}
    ]
    present = 0
    for feature, weight in weights.items():
        value = feature_library.numify(feature_vector.get(feature))
        if value is None:
            continue
        contribution = float(weight) * value
        z += contribution
        contribs.append({"feature": feature, "value": value,
                         "contribution": round(contribution, 6)})
        present += 1
    coverage = present / len(weights) if weights else 1.0
    return z, contribs, coverage


class ScorecardProvider(ScoringProvider):
    kind = ModelKind.TRAINED_GLOBAL

    def __init__(self, store: Optional[artifact_store.ArtifactStore] = None):
        self._store = store
        self._cache: Dict[str, Dict[str, Any]] = {}

    def _load(self, model_version: ModelVersion) -> Dict[str, Any]:
        uri = model_version.artifact_uri
        if not uri:
            raise ScoringUnavailable("model '%s' has no artifact" % model_version.version_label)
        if uri not in self._cache:
            store = self._store or artifact_store.default_store()
            try:
                card = artifact_store.get_json(store, uri)
                feature_library.validate_scorecard(card)
            except Exception as exc:  # noqa: BLE001 — any load/parse/validate failure
                raise ScoringUnavailable("cannot load scorecard: %s" % exc)
            self._cache[uri] = card
        return self._cache[uri]

    def score(self, feature_vector: Dict[str, Any],
              model_version: ModelVersion) -> ScoreResult:
        card = self._load(model_version)
        z, contribs, coverage = linear_score(card, feature_vector)

        prob = clamp(1.0 / (1.0 + math.exp(-z)), 0.02, 0.99)
        risk = clamp(1.0 - prob, 0.0, 1.0)
        confidence = clamp(0.20 + 0.75 * coverage, 0.10, 0.95)

        # Reasons: the strongest signed contributions, most influential first.
        ranked = sorted(contribs[1:], key=lambda c: abs(c["contribution"]), reverse=True)
        reasons = ["%s %s (%+.3f)" % (c["feature"], c["value"], c["contribution"])
                   for c in ranked[:4]]

        return ScoreResult(
            probability_of_repayment=round(prob, 4),
            risk_score=round(risk, 4),
            confidence=round(confidence, 4),
            model_version_id=model_version.id,
            model_version_label=model_version.version_label,
            reasons=reasons,
            feature_contributions=contribs,
            is_calibrated=bool(card.get("calibrated", False)),
        )
