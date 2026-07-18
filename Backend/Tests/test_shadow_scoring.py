"""Shadow scoring: challengers are scored and persisted for comparison but never
affect the decision, and a broken challenger cannot break an assessment."""
from App.Core.enums import ModelKind, UserRole
from App.Db.session import tenant_session
from App.Services import (
    artifact_store,
    engine_service,
    model_registry,
    request_service,
    shadow_service,
)
from App.Services.artifact_store import LocalArtifactStore
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    principal_for,
    set_employee,
)


def _register_shadow(db, uri, label="shadow-1"):
    return model_registry.register_model(
        db, principal_for(UserRole.SUPER_ADMIN, None), version_label=label,
        model_kind=ModelKind.TRAINED_GLOBAL, artifact_uri=uri,
        feature_lib_version="m4.feature-lib.v1")


def _assess(db, cid, eid):
    hr = principal_for(UserRole.HR_MANAGER, cid)
    req = request_service.create_request(
        db, hr, {"employee_id": str(eid), "requested_amount": 1000,
                 "requested_period_months": 3})
    return req, engine_service.assess(db, hr, req)


def test_champion_only_when_no_shadows(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    with tenant_session(cid) as db:
        req, rec = _assess(db, cid, eid)
        scores = shadow_service.list_scores(db, req.id)
        assert len(scores) == 1
        assert scores[0].role == "champion"
        assert scores[0].model_version_id == rec.model_version_id


def test_shadow_scored_but_decision_unaffected(app_engine, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    uri = artifact_store.put_json(artifact_store.default_store(), "s.json",
                                  {"intercept": 0.0, "weights": {"advance_to_net_ratio": -1.0}})
    with tenant_session(cid, is_super_admin=True) as db:
        shadow = _register_shadow(db, uri)
    with tenant_session(cid) as db:
        req, rec = _assess(db, cid, eid)
        # the decision is still the champion heuristic, not the shadow
        assert rec.model_version_id != shadow.id
        roles = {s.role: s for s in shadow_service.list_scores(db, req.id)}
        assert set(roles) == {"champion", "shadow"}
        assert roles["shadow"].model_version_id == shadow.id
        assert roles["champion"].model_version_id == rec.model_version_id


def test_broken_shadow_does_not_break_assessment(app_engine, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    # artifact weights an unknown feature -> scorecard load fails at serve time
    bad = artifact_store.put_json(artifact_store.default_store(), "bad.json",
                                  {"weights": {"nonsense_feature": 1.0}})
    with tenant_session(cid, is_super_admin=True) as db:
        _register_shadow(db, bad, label="broken-shadow")
    with tenant_session(cid) as db:
        req, rec = _assess(db, cid, eid)
        # assessment succeeded; only the champion was recorded (broken shadow skipped)
        scores = shadow_service.list_scores(db, req.id)
        assert [s.role for s in scores] == ["champion"]


def test_model_scores_endpoint_rbac(client, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    cid = make_company_with_policy(migrate_engine, "Acme")
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=20000)
    make_user(migrate_engine, cid, "hr@acme.com", "hr_manager")
    make_user(migrate_engine, cid, "comp@acme.com", "compliance_officer")
    make_user(migrate_engine, cid, "emp@acme.com", "employee", employee_id=eid)
    hr = bearer(access_for(client, "hr@acme.com"))
    rid = client.post("/api/v1/requests", headers=hr,
                      json={"employee_id": str(eid), "requested_amount": 1000,
                            "requested_period_months": 3}).json()["request"]["id"]

    comp = bearer(access_for(client, "comp@acme.com"))
    emp = bearer(access_for(client, "emp@acme.com"))
    ok = client.get("/api/v1/requests/%s/model-scores" % rid, headers=comp)
    assert ok.status_code == 200
    assert any(s["role"] == "champion" for s in ok.json()["items"])
    assert client.get("/api/v1/requests/%s/model-scores" % rid,
                      headers=emp).status_code == 403
