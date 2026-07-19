"""Performance/promotion HTTP surface: platform evaluate+promote gate, compliance
reads performance & decision-quality, monitoring via ops."""
import datetime

from sqlalchemy import text

from App.Services import artifact_store
from App.Services.artifact_store import LocalArtifactStore
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)

FAR_FUTURE = datetime.date.today() + datetime.timedelta(days=400)


def _portfolio_users(client, migrate_engine, tag):
    cid = make_company_with_policy(migrate_engine, name="Co-%s" % tag)
    make_user(migrate_engine, cid, "hr-%s@co.com" % tag, "hr_manager")
    make_user(migrate_engine, cid, "fin-%s@co.com" % tag, "finance_officer")
    make_user(migrate_engine, cid, "comp-%s@co.com" % tag, "compliance_officer")
    make_user(migrate_engine, None, "super-%s@velora.io" % tag, "super_admin")
    return cid


def _funded(client, migrate_engine, cid, tag, n_good=4, n_bad=4):
    hr = bearer(access_for(client, "hr-%s@co.com" % tag))
    fin = bearer(access_for(client, "fin-%s@co.com" % tag))
    recs = []
    for i in range(n_good + n_bad):
        e = make_employee(migrate_engine, cid, "E%d-%s" % (i, tag))
        set_employee(migrate_engine, e, net_salary=20000)
        rid = client.post("/api/v1/requests", headers=hr,
                          json={"employee_id": str(e), "requested_amount": 3000,
                                "requested_period_months": 3}).json()["request"]["id"]
        rec_id = client.post("/api/v1/requests/%s/decision" % rid, headers=fin,
                             json={"action": "approve"}).json()["id"]
        recs.append(rec_id)
        if i < n_good:
            client.post("/api/v1/advances/%s/payments" % rec_id, headers=fin,
                        json={"amount": 3000})
    # backdate half of each class into the train split
    backdated = recs[: n_good // 2] + recs[n_good: n_good + n_bad // 2]
    with migrate_engine.begin() as conn:
        for rid in backdated:
            conn.execute(text("UPDATE recommendations SET human_decision_at = :d "
                              "WHERE id = :i"),
                         {"d": datetime.datetime(2020, 1, 1), "i": rid})


def test_evaluate_gate_and_promote_flow(client, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    cid = _portfolio_users(client, migrate_engine, "pf1")
    _funded(client, migrate_engine, cid, "pf1")
    su = bearer(access_for(client, "super-pf1@velora.io"))

    client.post("/api/v1/ops/labels/generate", headers=su, json={"as_of": str(FAR_FUTURE)})
    ds = client.post("/api/v1/datasets", headers=su,
                     json={"split_at": str(datetime.date.today())}).json()
    model = client.post("/api/v1/models/train", headers=su,
                        json={"dataset_id": ds["id"]}).json()

    # Promotion blocked before evaluation.
    blocked = client.post("/api/v1/models/%s/promote" % model["id"], headers=su)
    assert blocked.status_code == 409

    ev = client.post("/api/v1/models/%s/evaluate" % model["id"], headers=su,
                     json={"dataset_id": ds["id"]})
    assert ev.status_code == 201, ev.text
    assert "verdict" in ev.json()

    # Compliance can read performance + evaluations.
    comp = bearer(access_for(client, "comp-pf1@co.com"))
    perf = client.get("/api/v1/models/%s/performance?dataset_id=%s" % (model["id"], ds["id"]),
                      headers=comp)
    assert perf.status_code == 200
    assert "auc" in perf.json()["metrics"]


def test_decision_quality_and_monitoring_endpoints(client, migrate_engine, monkeypatch, tmp_path):
    monkeypatch.setattr(artifact_store, "default_store",
                        lambda: LocalArtifactStore(str(tmp_path)))
    cid = _portfolio_users(client, migrate_engine, "pf2")
    _funded(client, migrate_engine, cid, "pf2", n_good=2, n_bad=4)
    su = bearer(access_for(client, "super-pf2@velora.io"))
    comp = bearer(access_for(client, "comp-pf2@co.com"))

    client.post("/api/v1/ops/labels/generate", headers=su, json={"as_of": str(FAR_FUTURE)})

    dq = client.get("/api/v1/analytics/decision-quality", headers=comp)
    assert dq.status_code == 200
    assert dq.json()["decided"] == 6

    mon = client.post("/api/v1/ops/monitoring/evaluate", headers=su,
                      json={"as_of": str(FAR_FUTURE), "company_id": str(cid)})
    assert mon.status_code == 200
    alerts = client.get("/api/v1/alerts", headers=comp)
    assert alerts.status_code == 200


def test_finance_cannot_evaluate_or_train(client, migrate_engine):
    cid = _portfolio_users(client, migrate_engine, "pf3")
    fin = bearer(access_for(client, "fin-pf3@co.com"))
    import uuid
    r = client.post("/api/v1/models/%s/evaluate" % uuid.uuid4(), headers=fin,
                    json={"dataset_id": str(uuid.uuid4())})
    assert r.status_code == 403
