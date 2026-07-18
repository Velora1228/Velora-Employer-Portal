"""Calibrated provider: a base scorecard wrapped with a logit-space calibration.

The artifact is ``{base: {intercept, weights}, calibration: {a, b}}``. Scoring
computes the base logit ``z`` then applies ``z' = a*z + b`` before the squash —
Platt-style calibration. Until real repayment labels mature (M6), the calibration
is the identity (a=1, b=0), so a calibrated model scores exactly like its base;
fitting a and b against outcomes is an M6 step. The interface and serving path are
in place now so that becomes a data step, not a code change.
"""
import math
from typing import Any, Dict, Optional

from App.Core.enums import ModelKind
from App.Core.errors import ScoringUnavailable, ValidationError
from App.Db.models import ModelVersion
from App.Services import artifact_store, feature_library
from App.Services.Scoring.base import ScoreResult, ScoringProvider, clamp
from App.Services.Scoring.scorecard import linear_score


def validate_calibrated(artifact: Dict[str, Any]) -> None:
    if not isinstance(artifact, dict) or "base" not in artifact:
        raise ValidationError("calibrated artifact needs a 'base' scorecard")
    feature_library.validate_scorecard(artifact["base"])
    cal = artifact.get("calibration", {})
    if not isinstance(cal, dict):
        raise ValidationError("calibration must be an object")
    for k in ("a", "b"):
        if k in cal and not isinstance(cal[k], (int, float)):
            raise ValidationError("calibration.%s must be numeric" % k)


class CalibratedProvider(ScoringProvider):
    kind = ModelKind.TRAINED_CALIBRATED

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
                art = artifact_store.get_json(store, uri)
                validate_calibrated(art)
            except Exception as exc:  # noqa: BLE001
                raise ScoringUnavailable("cannot load calibrated model: %s" % exc)
            self._cache[uri] = art
        return self._cache[uri]

    def score(self, feature_vector: Dict[str, Any],
              model_version: ModelVersion) -> ScoreResult:
        art = self._load(model_version)
        z, contribs, coverage = linear_score(art["base"], feature_vector)
        cal = art.get("calibration", {})
        a = float(cal.get("a", 1.0))
        b = float(cal.get("b", 0.0))
        z_cal = a * z + b

        prob = clamp(1.0 / (1.0 + math.exp(-z_cal)), 0.02, 0.99)
        risk = clamp(1.0 - prob, 0.0, 1.0)
        confidence = clamp(0.20 + 0.75 * coverage, 0.10, 0.95)
        reasons = ["calibrated (a=%.3f, b=%.3f)" % (a, b)]

        return ScoreResult(
            probability_of_repayment=round(prob, 4),
            risk_score=round(risk, 4),
            confidence=round(confidence, 4),
            model_version_id=model_version.id,
            model_version_label=model_version.version_label,
            reasons=reasons,
            feature_contributions=contribs,
            is_calibrated=True,
        )
