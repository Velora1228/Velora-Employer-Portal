"""Company onboarding over HTTP: super_admin mints tenants and provisioning
atomically seeds the default policy (v1)."""
from Tests.conftest import access_for, bearer, make_company, make_user


def _super(client, migrate_engine):
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    return bearer(access_for(client, "root@velora.co"))


def test_super_admin_creates_company_and_provisions_policy(client, migrate_engine):
    hdr = _super(client, migrate_engine)
    r = client.post("/api/v1/companies", headers=hdr,
                    json={"name": "Acme Corp", "industry": "manufacturing"})
    assert r.status_code == 201, r.text
    company = r.json()
    assert company["name"] == "Acme Corp"
    cid = company["id"]

    # The new tenant already has an active policy v1 seeded from DEFAULT_POLICY.
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    admin = bearer(access_for(client, "admin@acme.com"))
    pol = client.get("/api/v1/policy", headers=admin)
    assert pol.status_code == 200, pol.text
    body = pol.json()
    assert body["version"] == 1 and body["is_active"] is True
    assert float(body["max_advance_amount"]) == 50000
    assert body["min_tenure_months"] == 6


def test_non_super_cannot_create_company(client, migrate_engine):
    cid = make_company(migrate_engine, "Beta")
    make_user(migrate_engine, cid, "admin@beta.com", "company_admin")
    admin = bearer(access_for(client, "admin@beta.com"))
    r = client.post("/api/v1/companies", headers=admin, json={"name": "Sneaky"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "permission_denied"


def test_super_admin_can_read_company_by_id(client, migrate_engine):
    hdr = _super(client, migrate_engine)
    cid = client.post("/api/v1/companies", headers=hdr,
                      json={"name": "Gamma"}).json()["id"]
    got = client.get("/api/v1/companies/%s" % cid, headers=hdr)
    assert got.status_code == 200 and got.json()["name"] == "Gamma"


def test_company_name_required(client, migrate_engine):
    hdr = _super(client, migrate_engine)
    # empty name is a domain validation error (422), not a schema failure
    r = client.post("/api/v1/companies", headers=hdr, json={"name": "   "})
    assert r.status_code == 422
