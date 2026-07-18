"""Calibrated provider: wraps a base scorecard; identity calibration is a no-op,
non-identity shifts the probability, and the wrapper is dispatched by kind."""
import uuid

import pytest

from App.Core.enums import ModelKind, ModelStatus
from App.Core.errors import ScoringUnavailable
from App.Db.models import ModelVersion
from App.Services import artifact_store
from App.Services.artifact_store import LocalArtifactStore, put_json
from App.Services.Scoring.calibrated import CalibratedProvider
from App.Services.Scoring.scorecard import ScorecardProvider

_BASE = {"intercept": 0.5, "weights": {"tenure_months": 0.1}}
_FV = {"tenure_months": 10}


def _mv(uri, kind=ModelKind.TRAINED_CALIBRATED):
    return ModelVersion(id=uuid.uuid4(), version_label="cal-1", model_kind=kind,
                        status=ModelStatus.ACTIVE, artifact_uri=uri)


def test_identity_calibration_matches_base(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    base_uri = put_json(store, "base.json", _BASE)
    cal_uri = put_json(store, "cal.json",
                       {"base": _BASE, "calibration": {"a": 1.0, "b": 0.0}})
    base = ScorecardProvider(store=store).score(_FV, _mv(base_uri, ModelKind.TRAINED_GLOBAL))
    cal = CalibratedProvider(store=store).score(_FV, _mv(cal_uri))
    assert cal.is_calibrated is True
    assert cal.probability_of_repayment == base.probability_of_repayment


def test_non_identity_calibration_shifts(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    base_uri = put_json(store, "base.json", _BASE)
    cal_uri = put_json(store, "cal.json",
                       {"base": _BASE, "calibration": {"a": 1.0, "b": 1.0}})
    base = ScorecardProvider(store=store).score(_FV, _mv(base_uri, ModelKind.TRAINED_GLOBAL))
    cal = CalibratedProvider(store=store).score(_FV, _mv(cal_uri))
    assert cal.probability_of_repayment > base.probability_of_repayment


def test_invalid_base_refused(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    uri = put_json(store, "bad.json", {"base": {"weights": {"gender": 1.0}}})
    with pytest.raises(ScoringUnavailable):
        CalibratedProvider(store=store).score(_FV, _mv(uri))


def test_dispatched_by_kind(tmp_path, monkeypatch):
    from App.Services import scoring_service
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    uri = put_json(LocalArtifactStore(str(tmp_path)), "cal.json",
                   {"base": _BASE, "calibration": {"a": 1.0, "b": 0.0}})
    res = scoring_service.score(_FV, model_version=_mv(uri))
    assert res.is_calibrated is True
