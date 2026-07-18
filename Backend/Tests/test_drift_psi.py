"""Score drift via PSI: stable when distributions match, large under a shift, and
the endpoint reports before/after counts."""
import datetime

from App.Core.enums import UserRole
from App.Db.session import tenant_session
from App.Services import engine_service, request_service, skew_service
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    principal_for,
    set_employee,
)


def test_psi_zero_for_identical():
    dist = [0.1, 0.3, 0.5, 0.7, 0.9] * 20
    assert skew_service.psi(dist, dist) < 0.01


def test_psi_large_for_shift():
    baseline = [0.1] * 100
    current = [0.9] * 100
    assert skew_service.psi(baseline, current) > 0.25


def test_score_drift_splits_by_time(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        for i in range(3):
            eid = make_employee(migrate_engine, cid, "E%d" % i)
            set_employee(migrate_engine, eid, net_salary=20000)
            req = request_service.create_request(
                db, hr, {"employee_id": str(eid), "requested_amount": 1000,
                         "requested_period_months": 3})
            rec = engine_service.assess(db, hr, req)
        model_id = rec.model_version_id

    future = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
    with tenant_session(cid) as db:
        drift = skew_service.score_drift(db, model_id, future)
        # all champion scores predate `future` -> everything is baseline
        assert drift["n_baseline"] == 3 and drift["n_current"] == 0
        assert drift["psi"] is None  # cannot compute with an empty side


def test_score_drift_endpoint(client, migrate_engine):
    cid = make_company_with_policy(migrate_engine, "Acme")
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=20000)
    make_user(migrate_engine, cid, "hr@acme.com", "hr_manager")
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    hr = bearer(access_for(client, "hr@acme.com"))
    # generate at least one champion score for the active model
    client.post("/api/v1/requests", headers=hr,
                json={"employee_id": str(eid), "requested_amount": 1000,
                      "requested_period_months": 3})

    root = bearer(access_for(client, "root@velora.co"))
    active = client.get("/api/v1/models/active", headers=root).json()
    split = datetime.datetime.now(datetime.timezone.utc).isoformat()
    r = client.get("/api/v1/models/%s/score-drift" % active["id"],
                   headers=root, params={"split_at": split})
    assert r.status_code == 200, r.text
    assert "psi" in r.json() and "n_baseline" in r.json()
