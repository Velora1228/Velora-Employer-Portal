"""Change-role slice: role changes among tenant roles, the super-boundary
rejection, the session-invalidation policy, and the /users/roles catalog."""
from sqlalchemy import text

from Tests.conftest import access_for, bearer, make_company, make_user


def _login(client, email):
    return bearer(access_for(client, email))


def test_change_role_among_tenant_roles_succeeds(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    uid = make_user(migrate_engine, cid, "hr@acme.com", "hr_manager")
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    hdr = _login(client, "root@velora.co")
    r = client.patch("/api/v1/users/%s" % uid, headers=hdr, json={"role": "finance_officer"})
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "finance_officer"


def test_company_admin_changes_tenant_role_including_compliance(client, migrate_engine):
    cid = make_company(migrate_engine, "Beta")
    make_user(migrate_engine, cid, "admin@beta.com", "company_admin")
    uid = make_user(migrate_engine, cid, "hr@beta.com", "hr_manager")
    hdr = _login(client, "admin@beta.com")
    # §3 ruling: a company_admin may assign compliance_officer (audited).
    r = client.patch("/api/v1/users/%s" % uid, headers=hdr, json={"role": "compliance_officer"})
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "compliance_officer"


def test_change_role_rejects_super_boundary_both_directions(client, migrate_engine):
    cid = make_company(migrate_engine, "Gamma")
    tenant_id = make_user(migrate_engine, cid, "hr@gamma.com", "hr_manager")
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    other_super = make_user(migrate_engine, None, "root2@velora.co", "super_admin")
    hdr = _login(client, "root@velora.co")
    # promote tenant -> super: rejected
    r1 = client.patch("/api/v1/users/%s" % tenant_id, headers=hdr, json={"role": "super_admin"})
    assert r1.status_code == 422 and "isn't supported here" in r1.text, r1.text
    # demote super -> tenant: rejected (even though another super exists)
    r2 = client.patch("/api/v1/users/%s" % other_super, headers=hdr, json={"role": "company_admin"})
    assert r2.status_code == 422 and "isn't supported here" in r2.text, r2.text


def test_role_change_invalidates_all_sessions(client, migrate_engine):
    cid = make_company(migrate_engine, "Delta")
    uid = make_user(migrate_engine, cid, "hr@delta.com", "hr_manager")
    hr_tok = access_for(client, "hr@delta.com")           # login -> creates a refresh token row
    # sanity: the token works (hr_manager holds USER_READ)
    assert client.get("/api/v1/users", headers=bearer(hr_tok)).status_code == 200
    # an admin changes hr's role
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    admin = _login(client, "root@velora.co")
    assert client.patch("/api/v1/users/%s" % uid, headers=admin,
                        json={"role": "finance_officer"}).status_code == 200
    # POLICY: existing access token is rejected (token_version bumped) ...
    assert client.get("/api/v1/users", headers=bearer(hr_tok)).status_code == 401
    # ... and every refresh token for the user is revoked (must re-auth).
    with migrate_engine.begin() as conn:
        active = conn.execute(
            text("SELECT count(*) FROM refresh_tokens WHERE user_id=:u AND revoked_at IS NULL"),
            {"u": str(uid)},
        ).scalar()
    assert active == 0


def test_no_op_same_role_does_not_invalidate(client, migrate_engine):
    cid = make_company(migrate_engine, "Epsilon")
    uid = make_user(migrate_engine, cid, "hr@epsilon.com", "hr_manager")
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    hdr = _login(client, "root@velora.co")
    r = client.patch("/api/v1/users/%s" % uid, headers=hdr, json={"role": "hr_manager"})
    assert r.status_code == 200, r.text  # same role -> no change, no error


def test_roles_catalog_actor_scoped(client, migrate_engine):
    cid = make_company(migrate_engine, "Zeta")
    make_user(migrate_engine, cid, "admin@zeta.com", "company_admin")
    make_user(migrate_engine, None, "root@velora.co", "super_admin")

    def catalog(hdr):
        r = client.get("/api/v1/users/roles", headers=hdr)
        assert r.status_code == 200, r.text
        return {row["value"]: row for row in r.json()}

    # super_admin: sees the full catalog; super_admin assignable, labels present.
    sup = catalog(_login(client, "root@velora.co"))
    assert sup["super_admin"]["assignable"] is True
    assert sup["hr_manager"]["assignable"] is True
    assert sup["super_admin"]["scope"] == "platform"
    assert sup["hr_manager"]["label"] == "HR manager"

    # company_admin: tenant roles assignable (incl compliance_officer); super not.
    ca = catalog(_login(client, "admin@zeta.com"))
    assert ca["compliance_officer"]["assignable"] is True
    assert ca["company_admin"]["assignable"] is True
    assert ca["super_admin"]["assignable"] is False
    assert ca["super_admin"]["restriction"] and "platform" in ca["super_admin"]["restriction"].lower()
