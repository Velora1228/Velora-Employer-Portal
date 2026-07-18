"""The scoring provider abstraction: dispatch by model kind, heuristic parity,
structured contributions, and pluggability."""
import uuid

import pytest

from App.Core.enums import ModelKind, ModelStatus
from App.Core.errors import ScoringUnavailable
from App.Db.models import ModelVersion
from App.Db.session import tenant_session
from App.Services import scoring_service
from App.Services.Scoring.base import ScoreResult
from Tests.conftest import make_company


def _heuristic_mv(db):
    return scoring_service.active_model_version(db)


def _strong_profile():
    return {"tenure_months": 48, "net_salary": 6000.0, "employment_type": "full_time",
            "probation": False, "notice": False, "employment_horizon_months": None,
            "advance_to_net_ratio": 0.2, "existing_deduction_ratio": 0.0,
            "active_advance_count": 0}


def test_dispatch_uses_heuristic_provider(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid) as db:
        res = scoring_service.score(_strong_profile(), model_version=_heuristic_mv(db))
        # 0.90 base + 0.05 long-tenure bonus (tenure 48) — unchanged from M4
        assert res.probability_of_repayment == 0.95
        assert res.model_version_label == "heuristic-v0"


def test_contributions_present_and_reconcile(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid) as db:
        res = scoring_service.score(_strong_profile(), model_version=_heuristic_mv(db))
        assert res.feature_contributions[0]["feature"] == "intercept"
        # no penalties on a strong profile -> only the intercept, equal to prob
        total = sum(c["contribution"] for c in res.feature_contributions)
        assert round(total, 4) == res.probability_of_repayment


def test_contributions_capture_penalties(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    risky = _strong_profile()
    risky.update({"notice": True, "probation": True})
    with tenant_session(cid) as db:
        res = scoring_service.score(risky, model_version=_heuristic_mv(db))
        feats = {c["feature"] for c in res.feature_contributions}
        assert {"notice", "probation"} <= feats


def test_unregistered_kind_raises(app_engine, migrate_engine):
    # a trained model with no provider registered yet must fail loudly
    mv = ModelVersion(id=uuid.uuid4(), version_label="ghost",
                      model_kind=ModelKind.TRAINED_GLOBAL, status=ModelStatus.ACTIVE)
    with pytest.raises(ScoringUnavailable):
        scoring_service.score(_strong_profile(), model_version=mv)


def test_provider_is_pluggable(app_engine, migrate_engine):
    class DummyProvider:
        kind = ModelKind.TRAINED_GLOBAL

        def score(self, feature_vector, model_version):
            return ScoreResult(0.5, 0.5, 0.5, model_version.id,
                               model_version.version_label, is_calibrated=False)

    original = dict(scoring_service._PROVIDERS)
    try:
        scoring_service.register_provider(DummyProvider())
        mv = ModelVersion(id=uuid.uuid4(), version_label="dummy",
                          model_kind=ModelKind.TRAINED_GLOBAL, status=ModelStatus.ACTIVE)
        res = scoring_service.score(_strong_profile(), model_version=mv)
        assert res.probability_of_repayment == 0.5
    finally:
        scoring_service._PROVIDERS.clear()
        scoring_service._PROVIDERS.update(original)
