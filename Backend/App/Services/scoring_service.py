"""Scoring dispatch.

The engine calls ``score(feature_vector, model_version=...)``; this module routes
to the provider registered for that model's *kind*. Adding a new model kind is
registering a provider here — the engine is untouched. ``active_model_version``
delegates to the model registry (kept as a stable alias the engine already uses).

Providers are registered lazily so importing this module has no import-time side
effects beyond the always-present heuristic baseline.
"""
import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from App.Core.enums import ModelKind
from App.Core.errors import ScoringUnavailable
from App.Db.models import ModelVersion
from App.Services import model_registry
from App.Services.Scoring import CalibratedProvider, HeuristicProvider, ScorecardProvider
from App.Services.Scoring.base import ScoreResult, ScoringProvider

# Kind -> provider.
_PROVIDERS: Dict[ModelKind, ScoringProvider] = {
    ModelKind.HEURISTIC: HeuristicProvider(),
    ModelKind.TRAINED_GLOBAL: ScorecardProvider(),
    ModelKind.TRAINED_CALIBRATED: CalibratedProvider(),
}


def register_provider(provider: ScoringProvider) -> None:
    """Register (or replace) the provider for a model kind."""
    _PROVIDERS[provider.kind] = provider


def provider_for(model_version: ModelVersion) -> ScoringProvider:
    provider = _PROVIDERS.get(model_version.model_kind)
    if provider is None:
        raise ScoringUnavailable(
            "no scoring provider for model kind '%s'" % model_version.model_kind.value)
    return provider


def score(feature_vector: Dict[str, Any], *, model_version: ModelVersion) -> ScoreResult:
    return provider_for(model_version).score(feature_vector, model_version)


def active_model_version(
    db: Session, *, company_id: Optional[uuid.UUID] = None
) -> ModelVersion:
    """The model version scoring runs under, resolved by scope (see registry)."""
    return model_registry.get_active_model(db, company_id=company_id)
