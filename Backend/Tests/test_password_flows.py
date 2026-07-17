"""Forced reset, self-service reset, and token_version revocation."""
from sqlalchemy import text

from Tests.conftest import DEFAULT_PASSWORD, bearer, login, make_company, make_user

NEW_PASSWORD = "N3wStr0ngPass!!"


def test_forced_reset_blocks_resources_until_changed(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin", must_reset_password=True)

    body = login(client, "boss@acme.com")
    assert body["status"] == "password_reset_required"
    reset_token = body["reset_token"]
    assert "access_token" not in body or body.get("access_token") is None

    # Completing the forced reset returns real tokens.
    r = client.post("/api/v1/auth/password/forced-reset",
                    json={"reset_token": reset_token, "new_password": NEW_PASSWORD})
    assert r.status_code == 200
    access = r.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=bearer(access)).status_code == 200

    # Old password no longer works (401 -> no status field); new one logs in.
    assert login(client, "boss@acme.com", DEFAULT_PASSWORD).get("status") != "authenticated"
    assert login(client, "boss@acme.com", NEW_PASSWORD).get("status") == "authenticated"


def test_forgot_password_always_returns_200(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    known = client.post("/api/v1/auth/password/forgot", json={"email": "boss@acme.com"})
    unknown = client.post("/api/v1/auth/password/forgot", json={"email": "ghost@acme.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()


def test_reset_token_is_single_use(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    uid = make_user(migrate_engine, cid, "boss@acme.com", "company_admin")

    # Capture the raw reset token by inserting a known one directly.
    from App.Core.security import sha256_hex
    raw = "known-reset-token-value-123456"
    with migrate_engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO password_reset_tokens (user_id, company_id, token_hash, purpose, expires_at) "
            "VALUES (:u, :c, :h, 'forgot', now() + interval '10 minutes')"),
            {"u": str(uid), "c": str(cid), "h": sha256_hex(raw)})

    first = client.post("/api/v1/auth/password/reset",
                        json={"token": raw, "new_password": NEW_PASSWORD})
    assert first.status_code == 200
    second = client.post("/api/v1/auth/password/reset",
                         json={"token": raw, "new_password": "An0therPass!!"})
    assert second.status_code == 401  # already used


def test_password_change_bumps_token_version_and_revokes(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    body = login(client, "boss@acme.com")
    access = body["access_token"]

    # Change password (authenticated).
    r = client.post("/api/v1/auth/password/change",
                    headers=bearer(access),
                    json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD})
    assert r.status_code == 200

    # The previously-issued access token is now rejected (token_version bumped).
    assert client.get("/api/v1/auth/me", headers=bearer(access)).status_code == 401


def test_change_password_rejects_wrong_current(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    access = login(client, "boss@acme.com")["access_token"]
    r = client.post("/api/v1/auth/password/change",
                    headers=bearer(access),
                    json={"current_password": "wrong-one", "new_password": NEW_PASSWORD})
    assert r.status_code == 401
