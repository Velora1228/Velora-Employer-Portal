"""Policy provisioning, immutable versioning, merge semantics, and RBAC."""
from sqlalchemy import func, select

from App.Db.models import PolicyRules
from App.Db.session import tenant_session
from App.Services import policy_service
from Tests.conftest import access_for, bearer, make_company, make_user


def _company_with_admin(client, migrate_engine):
    """A super-created company (so it has policy v1) + a company_admin token."""
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    root = bearer(access_for(client, "root@velora.co"))
    cid = client.post("/api/v1/companies", headers=root,
                      json={"name": "Policy Co"}).json()["id"]
    make_user(migrate_engine, cid, "admin@policy.co", "company_admin")
    return cid, bearer(access_for(client, "admin@policy.co"))


def test_publish_supersedes_with_new_version_and_merges(client, migrate_engine):
    cid, admin = _company_with_admin(client, migrate_engine)
    r = client.post("/api/v1/policy", headers=admin,
                    json={"max_advance_amount": 75000})
    assert r.status_code == 201, r.text
    v2 = r.json()
    assert v2["version"] == 2 and v2["is_active"] is True
    assert float(v2["max_advance_amount"]) == 75000
    # unspecified fields are carried forward from v1 (merge, not replace)
    assert v2["min_tenure_months"] == 6

    # GET returns the newest active version
    assert client.get("/api/v1/policy", headers=admin).json()["version"] == 2


def test_prior_version_is_retained_and_deactivated(client, migrate_engine):
    cid, admin = _company_with_admin(client, migrate_engine)
    client.post("/api/v1/policy", headers=admin, json={"max_concurrent_advances": 3})
    # Two immutable rows exist; exactly one is active.
    with tenant_session(cid) as db:
        rows = db.execute(
            select(PolicyRules).order_by(PolicyRules.version)
        ).scalars().all()
        assert [p.version for p in rows] == [1, 2]
        assert [p.is_active for p in rows] == [False, True]
        assert rows[0].effective_to is not None  # v1 was closed out


def test_publish_validation_rejects_bad_fraction(client, migrate_engine):
    _, admin = _company_with_admin(client, migrate_engine)
    r = client.post("/api/v1/policy", headers=admin,
                    json={"max_advance_pct_of_salary": 2.0})
    assert r.status_code == 422
    assert "max_advance_pct_of_salary" in r.json()["error"]["details"]["fields"]


def test_policy_read_role_cannot_publish(client, migrate_engine):
    cid, _ = _company_with_admin(client, migrate_engine)
    make_user(migrate_engine, cid, "hr@policy.co", "hr_manager")  # POLICY_READ only
    hr = bearer(access_for(client, "hr@policy.co"))
    assert client.get("/api/v1/policy", headers=hr).status_code == 200
    denied = client.post("/api/v1/policy", headers=hr, json={"max_advance_amount": 1})
    assert denied.status_code == 403


def test_get_policy_404_when_company_never_onboarded(client, migrate_engine):
    # A raw company (created without the onboarding flow) has no policy.
    cid = make_company(migrate_engine, "Raw Co")
    make_user(migrate_engine, cid, "admin@raw.co", "company_admin")
    admin = bearer(access_for(client, "admin@raw.co"))
    assert client.get("/api/v1/policy", headers=admin).status_code == 404


def test_provision_default_policy_is_idempotent(app_engine, migrate_engine):
    cid = make_company(migrate_engine, "Idem Co")
    with tenant_session(cid, is_super_admin=True) as db:
        first = policy_service.provision_default_policy(db, cid)
        assert first.version == 1
    with tenant_session(cid, is_super_admin=True) as db:
        again = policy_service.provision_default_policy(db, cid)
        assert again.version == 1  # returns existing, does not create v2
    with tenant_session(cid) as db:
        count = db.execute(
            select(func.count()).select_from(PolicyRules)
            .where(PolicyRules.company_id == cid)
        ).scalar_one()
        assert count == 1
