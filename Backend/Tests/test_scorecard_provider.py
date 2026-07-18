"""ScorecardProvider: exact logistic math, faithful contributions, missing-feature
handling, and refusal of invalid artifacts."""
import math
import uuid

import pytest

from App.Core.enums import ModelKind, ModelStatus
from App.Core.errors import ScoringUnavailable
from App.Db.models import ModelVersion
from App.Services.artifact_store import LocalArtifactStore, put_json
from App.Services.Scoring.scorecard import ScorecardProvider


def _mv(uri):
    return ModelVersion(id=uuid.uuid4(), version_label="scorecard-1",
                        model_kind=ModelKind.TRAINED_GLOBAL, status=ModelStatus.ACTIVE,
                        artifact_uri=uri)


def test_logistic_math_and_contributions(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    uri = put_json(store, "m.json", {"intercept": 0.0, "weights": {"tenure_months": 0.1}})
    provider = ScorecardProvider(store=store)
    res = provider.score({"tenure_months": 10}, _mv(uri))
    # z = 0 + 0.1*10 = 1.0 -> sigmoid(1)
    assert res.probability_of_repayment == round(1 / (1 + math.exp(-1.0)), 4)
    tenure_contrib = next(c for c in res.feature_contributions
                          if c["feature"] == "tenure_months")
    assert tenure_contrib["contribution"] == pytest.approx(1.0)


def test_missing_feature_skipped_and_lowers_confidence(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    uri = put_json(store, "m.json",
                   {"intercept": 0.0, "weights": {"tenure_months": 0.1, "net_salary": 0.001}})
    provider = ScorecardProvider(store=store)
    full = provider.score({"tenure_months": 10, "net_salary": 5000}, _mv(uri))
    partial = provider.score({"tenure_months": 10}, _mv(uri))  # net missing
    assert partial.confidence < full.confidence


def test_calibrated_flag_passes_through(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    uri = put_json(store, "m.json",
                   {"intercept": 0.5, "weights": {}, "calibrated": True})
    res = ScorecardProvider(store=store).score({}, _mv(uri))
    assert res.is_calibrated is True


def test_invalid_scorecard_is_refused(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    uri = put_json(store, "bad.json", {"weights": {"gender": 1.0}})  # protected feature
    with pytest.raises(ScoringUnavailable):
        ScorecardProvider(store=store).score({}, _mv(uri))
