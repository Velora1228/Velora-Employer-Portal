"""Admin user-management safety invariants (Harden & Certify slice):
  · a user cannot deactivate their own account
  · the last active super_admin cannot be deactivated or demoted (UI-irrecoverable)
Normal tenant-user deactivation must keep working (regression guard)."""
from Tests.conftest import access_for, bearer, make_company, make_user


def _login(client, email):
    return bearer(access_for(client, email))


def test_cannot_deactivate_own_account(client, migrate_engine):
    root_id = make_user(migrate_engine, None, "root@velora.co", "super_admin")
    hdr = _login(client, "root@velora.co")
    r = client.post("/api/v1/users/%s/deactivate" % root_id, headers=hdr)
    assert r.status_code == 422, r.text
    assert "own account" in r.text


def test_cannot_demote_last_super_admin(client, migrate_engine):
    root_id = make_user(migrate_engine, None, "root@velora.co", "super_admin")
    hdr = _login(client, "root@velora.co")
    # Only super in the system demotes itself to a tenant role -> would zero out supers.
    r = client.patch("/api/v1/users/%s" % root_id, headers=hdr,
                     json={"role": "company_admin"})
    assert r.status_code == 422, r.text
    assert "last active super administrator" in r.text


def test_can_deactivate_a_super_when_another_exists(client, migrate_engine):
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    other_id = make_user(migrate_engine, None, "root2@velora.co", "super_admin")
    hdr = _login(client, "root@velora.co")
    r = client.post("/api/v1/users/%s/deactivate" % other_id, headers=hdr)
    assert r.status_code == 200, r.text
    # floor still holds afterward: root is now the last active super
    root_self = client.get("/api/v1/users", headers=hdr).json()
    active_supers = [u for u in root_self if u["role"] == "super_admin" and u["is_active"]]
    assert len(active_supers) == 1


# NOTE (discovered during this slice): demoting a super_admin to a tenant role
# via PATCH currently cannot succeed — UserUpdateRequest carries no company_id and
# the DB CHECK `ck_users_non_super_admin_has_company` requires one, so the write
# raises IntegrityError (-> 500). That belongs to the CHANGE-ROLE slice (extend
# the update contract + handle the constraint), NOT this hardening slice. The
# floor guard's "permit when another super exists" branch is proven by
# test_can_deactivate_a_super_when_another_exists above (deactivation, which has
# no company_id coupling).


def test_normal_tenant_user_deactivation_still_works(client, migrate_engine):
    cid = make_company(migrate_engine, "Beta")
    make_user(migrate_engine, None, "root@velora.co", "super_admin")
    victim_id = make_user(migrate_engine, cid, "hr@beta.com", "hr_manager")
    hdr = _login(client, "root@velora.co")
    r = client.post("/api/v1/users/%s/deactivate" % victim_id, headers=hdr)
    assert r.status_code == 200, r.text
