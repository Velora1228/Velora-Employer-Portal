"""Refresh-token rotation, reuse detection, and cookie hardening."""
from Tests.conftest import make_company, make_user

COOKIE = "velora_refresh"


def _login(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    return client.post("/api/v1/auth/login",
                       json={"email": "boss@acme.com", "password": "Sup3rSecret!!42"})


def test_refresh_rotates_and_issues_new_access(client, migrate_engine):
    _login(client, migrate_engine)
    r = client.post("/api/v1/auth/refresh")
    assert r.status_code == 200
    assert r.json()["access_token"]
    assert COOKIE in r.cookies  # a new refresh cookie was set


def test_refresh_cookie_is_httponly_and_scoped(client, migrate_engine):
    login = _login(client, migrate_engine)
    set_cookie = login.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "Path=/api/v1/auth" in set_cookie
    assert "SameSite=strict" in set_cookie.lower() or "samesite=strict" in set_cookie.lower()


def test_refresh_reuse_detected_and_family_revoked(client, migrate_engine):
    _login(client, migrate_engine)
    # Grab the original refresh token value from the cookie jar.
    original = client.cookies.get(COOKIE)

    # First rotation succeeds (client cookie jar updates to the new token).
    assert client.post("/api/v1/auth/refresh").status_code == 200
    rotated = client.cookies.get(COOKIE)

    # Replay the ORIGINAL (now-rotated) token -> reuse -> family revoked.
    client.cookies.set(COOKIE, original)
    replay = client.post("/api/v1/auth/refresh")
    assert replay.status_code == 401

    # The legitimately-rotated token is now dead too (whole family revoked).
    client.cookies.set(COOKIE, rotated)
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_refresh_without_cookie_rejected(client, migrate_engine):
    _login(client, migrate_engine)
    client.cookies.clear()
    assert client.post("/api/v1/auth/refresh").status_code == 401
