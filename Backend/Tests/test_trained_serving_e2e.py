"""End-to-end: a registered+promoted scorecard model serves the engine — the
full trained path runs without any engine change."""
import math

from App.Core.enums import ModelKind, UserRole
from App.Db.session import tenant_session
from App.Services import artifact_store, engine_service, model_registry, request_service
from App.Services.artifact_store import LocalArtifactStore
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def test_promoted_scorecard_serves_the_engine(app_engine, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)

    scorecard = {"intercept": 2.0, "weights": {"advance_to_net_ratio": -1.0}}
    uri = artifact_store.put_json(artifact_store.default_store(), "models/e2e.json", scorecard)

    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid, is_super_admin=True) as db:
        mv = model_registry.register_model(
            db, principal_for(UserRole.SUPER_ADMIN, None),
            version_label="scorecard-e2e", model_kind=ModelKind.TRAINED_GLOBAL,
            artifact_uri=uri, feature_lib_version="m4.feature-lib.v1")
        model_registry.promote_model(db, principal_for(UserRole.SUPER_ADMIN, None), mv.id)

    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 1000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)

        # the recommendation was scored by the scorecard model, not the heuristic
        assert rec.model_version_id == mv.id
        assert rec.explanation_json["model_version"] == "scorecard-e2e"
        # z = 2.0 + (-1.0 * (1000/5000)) = 1.8 -> sigmoid(1.8)
        expected = round(1 / (1 + math.exp(-1.8)), 4)
        assert float(rec.probability_of_repayment) == expected
