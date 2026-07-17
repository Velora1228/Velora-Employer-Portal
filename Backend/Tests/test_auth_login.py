"""Login flow: happy path, failures, lockout, anti-enumeration."""
from Tests.conftest import DEFAULT_PASSWORD, make_company, make_user


def _setup(migrate_engine, **flags):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin", **flags)
    return cid


def test_login_success_sets_cookie_and_access_token(client, migrate_engine):
    _setup(migrate_engine)
    r = client.post("/api/v1/auth/login",
                    json={"email": "boss@acme.com", "password": DEFAULT_PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "authenticated"
    assert body["access_token"]
    assert "velora_refresh" in r.cookies


def test_wrong_password_rejected_generically(client, migrate_engine):
    _setup(migrate_engine)
    r = client.post("/api/v1/auth/login",
                    json={"email": "boss@acme.com", "password": "nope"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "authentication_failed"


def test_unknown_user_same_response_as_wrong_password(client, migrate_engine):
    _setup(migrate_engine)
    unknown = client.post("/api/v1/auth/login",
                          json={"email": "ghost@acme.com", "password": "whatever12"})
    wrong = client.post("/api/v1/auth/login",
                        json={"email": "boss@acme.com", "password": "whatever12"})
    # Identical status + body shape -> no user enumeration.
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_inactive_user_cannot_log_in(client, migrate_engine):
    _setup(migrate_engine, is_active=False)
    r = client.post("/api/v1/auth/login",
                    json={"email": "boss@acme.com", "password": DEFAULT_PASSWORD})
    assert r.status_code == 401


def test_lockout_after_repeated_failures(client, migrate_engine):
    _setup(migrate_engine)
    for _ in range(5):
        client.post("/api/v1/auth/login",
                    json={"email": "boss@acme.com", "password": "bad-guess-123"})
    # Even the correct password is now refused with 423 while locked.
    r = client.post("/api/v1/auth/login",
                    json={"email": "boss@acme.com", "password": DEFAULT_PASSWORD})
    assert r.status_code == 423
    assert r.json()["error"]["code"] == "account_locked"
