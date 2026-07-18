"""Model-registry HTTP surface: registration + artifact upload, lifecycle, RBAC."""
from App.Services import artifact_store
from App.Services.artifact_store import LocalArtifactStore
from Tests.conftest import access_for, bearer, make_company, make_user


def _super(client, migrate_engine):
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    return bearer(access_for(client, "root@velora.co"))


def _scorecard_body(label="scorecard-1"):
    return {"version_label": label, "model_kind": "trained_global",
            "artifact": {"intercept": 0.0, "weights": {"tenure_months": 0.01}},
            "feature_lib_version": "m4.feature-lib.v1"}


def test_register_stores_artifact_and_enters_shadow(client, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    hdr = _super(client, migrate_engine)
    r = client.post("/api/v1/models", headers=hdr, json=_scorecard_body())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "shadow"
    assert body["artifact_uri"].startswith("local://")
    # the artifact really landed in the store
    assert artifact_store.get_json(LocalArtifactStore(str(tmp_path)),
                                   body["artifact_uri"])["intercept"] == 0.0


def test_register_requires_manage_permission(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    admin = bearer(access_for(client, "admin@acme.com"))
    r = client.post("/api/v1/models", headers=admin, json=_scorecard_body())
    assert r.status_code == 403


def test_trained_model_requires_artifact(client, migrate_engine):
    hdr = _super(client, migrate_engine)
    r = client.post("/api/v1/models", headers=hdr,
                    json={"version_label": "no-art", "model_kind": "trained_global"})
    assert r.status_code == 422


def test_promote_and_active_reflects(client, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    hdr = _super(client, migrate_engine)
    mid = client.post("/api/v1/models", headers=hdr, json=_scorecard_body()).json()["id"]
    promoted = client.post("/api/v1/models/%s/promote" % mid, headers=hdr)
    assert promoted.status_code == 200 and promoted.json()["status"] == "active"
    active = client.get("/api/v1/models/active", headers=hdr)
    assert active.json()["id"] == mid


def test_cannot_retire_only_active_via_api(client, migrate_engine):
    hdr = _super(client, migrate_engine)
    active_id = client.get("/api/v1/models/active", headers=hdr).json()["id"]
    r = client.post("/api/v1/models/%s/retire" % active_id, headers=hdr)
    assert r.status_code == 409


def test_compliance_can_read_employee_cannot(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "comp@acme.com", "compliance_officer")
    make_user(migrate_engine, cid, "emp@acme.com", "employee")
    comp = bearer(access_for(client, "comp@acme.com"))
    emp = bearer(access_for(client, "emp@acme.com"))
    assert client.get("/api/v1/models", headers=comp).status_code == 200
    assert client.get("/api/v1/models", headers=emp).status_code == 403
