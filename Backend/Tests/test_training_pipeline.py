"""Offline distillation trainer: reads the snapshot feature store, fits a
scorecard deterministically, refuses protected features, and registers a shadow
model that serves through the real path."""
import pytest

from App.Core.enums import ModelKind, ModelStatus, UserRole
from App.Core.errors import ValidationError
from App.Db.session import tenant_session
from App.Services import engine_service, feature_library, request_service
from App.Services.artifact_store import LocalArtifactStore, get_json
from App.Services.Scoring.scorecard import ScorecardProvider
from App.Services.Training import pipeline
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def _seed_snapshots(migrate_engine, cid, n=6):
    """Assess a spread of employees to populate recommendation_features."""
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        for i in range(n):
            eid = make_employee(migrate_engine, cid, "E%d" % i)
            set_employee(migrate_engine, eid, net_salary=3000 + i * 800,
                         notice_flag=(i % 2 == 0))
            req = request_service.create_request(
                db, hr, {"employee_id": str(eid), "requested_amount": 1000 + i * 200,
                         "requested_period_months": 2 + (i % 3)})
            engine_service.assess(db, hr, req)


def test_train_registers_shadow_scorecard(app_engine, migrate_engine, tmp_path):
    cid = make_company_with_policy(migrate_engine)
    _seed_snapshots(migrate_engine, cid)
    store = LocalArtifactStore(str(tmp_path))
    with tenant_session(cid, is_super_admin=True) as db:
        mv = pipeline.train_distilled(
            db, principal_for(UserRole.SUPER_ADMIN, None), store=store,
            version_label="distilled-1")
        assert mv.model_kind == ModelKind.TRAINED_GLOBAL
        assert mv.status == ModelStatus.SHADOW      # never auto-promoted
        assert mv.feature_lib_version == "m4.feature-lib.v1"
        assert mv.metrics_json["method"] == "distillation"
        assert mv.metrics_json["n_samples"] >= 6

        card = get_json(store, mv.artifact_uri)
        # only known, non-protected features are weighted
        feature_library.validate_scorecard(card)
        assert set(card["weights"]).issubset(set(feature_library.SCORECARD_FEATURES))


def test_distilled_model_approximates_heuristic_and_serves(app_engine, migrate_engine, tmp_path):
    cid = make_company_with_policy(migrate_engine)
    _seed_snapshots(migrate_engine, cid)
    store = LocalArtifactStore(str(tmp_path))
    with tenant_session(cid, is_super_admin=True) as db:
        mv = pipeline.train_distilled(
            db, principal_for(UserRole.SUPER_ADMIN, None), store=store,
            version_label="distilled-2")
        # distillation should track the heuristic reasonably closely
        assert mv.metrics_json["train_mae"] < 0.15
        # and the artifact serves through the real provider without error
        provider = ScorecardProvider(store=store)
        res = provider.score({"tenure_months": 30, "net_salary": 5000,
                              "advance_to_net_ratio": 0.2}, mv)
        assert 0.0 <= res.probability_of_repayment <= 1.0


def test_fit_is_deterministic():
    vectors = [{"tenure_months": t, "net_salary": s, "notice": bool(t % 2)}
               for t, s in [(6, 3000), (24, 5000), (48, 8000), (2, 2500)]]
    targets = [0.6, 0.9, 0.95, 0.4]
    a, _ = pipeline.fit_scorecard(vectors, targets)
    b, _ = pipeline.fit_scorecard(vectors, targets)
    assert a == b


def test_no_snapshots_raises(app_engine, migrate_engine, tmp_path):
    cid = make_company_with_policy(migrate_engine)  # no assessments -> no snapshots
    with tenant_session(cid, is_super_admin=True) as db:
        with pytest.raises(ValidationError):
            pipeline.train_distilled(db, principal_for(UserRole.SUPER_ADMIN, None),
                                     store=LocalArtifactStore(str(tmp_path)))
