"""Dataset + training HTTP surface: platform-only build/train, compliance reads."""
import datetime

from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)

FAR_FUTURE = datetime.date.today() + datetime.timedelta(days=400)


def _funded_portfolio(client, migrate_engine, tag):
    cid = make_company_with_policy(migrate_engine, name="Co-%s" % tag)
    make_user(migrate_engine, cid, "hr-%s@co.com" % tag, "hr_manager")
    make_user(migrate_engine, cid, "fin-%s@co.com" % tag, "finance_officer")
    make_user(migrate_engine, cid, "comp-%s@co.com" % tag, "compliance_officer")
    make_user(migrate_engine, None, "super-%s@velora.io" % tag, "super_admin")
    hr = bearer(access_for(client, "hr-%s@co.com" % tag))
    fin = bearer(access_for(client, "fin-%s@co.com" % tag))
    for i in range(4):
        e = make_employee(migrate_engine, cid, "E%d-%s" % (i, tag))
        set_employee(migrate_engine, e, net_salary=20000)
        rid = client.post("/api/v1/requests", headers=hr,
                          json={"employee_id": str(e), "requested_amount": 3000,
                                "requested_period_months": 3}).json()["request"]["id"]
        rec_id = client.post("/api/v1/requests/%s/decision" % rid, headers=fin,
                             json={"action": "approve"}).json()["id"]
        if i < 2:  # settle half -> good; leave half -> bad
            client.post("/api/v1/advances/%s/payments" % rec_id, headers=fin,
                        json={"amount": 3000})
    return cid, tag


def test_build_and_train_platform_flow(client, migrate_engine):
    cid, tag = _funded_portfolio(client, migrate_engine, "d1")
    su = bearer(access_for(client, "super-%s@velora.io" % tag))
    comp = bearer(access_for(client, "comp-%s@co.com" % tag))

    client.post("/api/v1/ops/labels/generate", headers=su,
                json={"as_of": str(FAR_FUTURE)})
    build = client.post("/api/v1/datasets", headers=su,
                        json={"split_at": str(FAR_FUTURE + datetime.timedelta(days=1))})
    assert build.status_code == 201, build.text
    ds = build.json()
    assert ds["n_good"] == 2 and ds["n_bad"] == 2

    # compliance can read datasets, cannot build.
    assert client.get("/api/v1/datasets", headers=comp).status_code == 200
    assert client.post("/api/v1/datasets", headers=comp,
                       json={"split_at": str(FAR_FUTURE)}).status_code == 403

    trained = client.post("/api/v1/models/train", headers=su,
                          json={"dataset_id": ds["id"]})
    assert trained.status_code == 201, trained.text
    assert trained.json()["status"] == "shadow"
    assert trained.json()["model_kind"] == "trained_global"


def test_training_is_platform_only(client, migrate_engine):
    cid, tag = _funded_portfolio(client, migrate_engine, "d2")
    fin = bearer(access_for(client, "fin-%s@co.com" % tag))
    import uuid
    denied = client.post("/api/v1/models/train", headers=fin,
                         json={"dataset_id": str(uuid.uuid4())})
    assert denied.status_code == 403
