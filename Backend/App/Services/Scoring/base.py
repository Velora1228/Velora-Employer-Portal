"""The scoring provider contract.

A ``ScoringProvider`` maps a feature vector + the ``model_versions`` row it runs
under to a ``ScoreResult``. Each model *kind* (heuristic, trained scorecard,
calibrated wrapper) is one provider; the engine never knows which — it calls the
dispatcher in ``scoring_service`` and gets the same shape back. This is the seam
that lets a trained model replace the heuristic as a registration, not a rewrite.

``ScoreResult`` carries structured ``feature_contributions`` so every provider
explains itself uniformly (heuristic: rule deltas; scorecard: weight x value).
"""
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Protocol, runtime_checkable

from App.Core.enums import ModelKind
from App.Db.models import ModelVersion


@dataclass
class ScoreResult:
    probability_of_repayment: float   # [0, 1]
    risk_score: float                 # [0, 1], higher = riskier
    confidence: float                 # [0, 1]
    model_version_id: uuid.UUID
    model_version_label: str
    reasons: List[str] = field(default_factory=list)
    # Per-feature attributions: {feature, value, contribution}. For a linear
    # scorecard these sum (with the intercept) to the pre-squash score; for the
    # heuristic they are the additive probability deltas.
    feature_contributions: List[Dict[str, Any]] = field(default_factory=list)
    is_calibrated: bool = False


@runtime_checkable
class ScoringProvider(Protocol):
    """Implemented by each model kind. Stateless w.r.t. the request; any model
    parameters live on the provider (loaded from the artifact) or the passed
    ``model_version``."""

    kind: ModelKind

    def score(self, feature_vector: Dict[str, Any],
              model_version: ModelVersion) -> ScoreResult:
        ...


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
