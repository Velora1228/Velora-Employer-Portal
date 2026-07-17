"""MFA enrollment + login challenge + recovery codes."""
import pyotp

from Tests.conftest import DEFAULT_PASSWORD, bearer, login, make_company, make_user


def _enroll(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "boss@acme.com", "company_admin")
    access = login(client, "boss@acme.com")["access_token"]

    start = client.post("/api/v1/auth/mfa/enroll/start", headers=bearer(access))
    secret = start.json()["secret"]
    code = pyotp.TOTP(secret).now()
    verify = client.post("/api/v1/auth/mfa/enroll/verify",
                         headers=bearer(access), json={"code": code})
    assert verify.status_code == 200
    recovery_codes = verify.json()["recovery_codes"]
    return secret, recovery_codes


def test_enroll_activates_mfa_and_returns_recovery_codes(client, migrate_engine):
    secret, codes = _enroll(client, migrate_engine)
    assert secret
    assert len(codes) == 10


def test_login_requires_mfa_after_enrollment(client, migrate_engine):
    secret, _ = _enroll(client, migrate_engine)
    body = login(client, "boss@acme.com")
    assert body["status"] == "mfa_required"
    assert body.get("access_token") is None
    mfa_token = body["mfa_token"]

    # The mfa-pending token grants no resource access.
    assert client.get("/api/v1/auth/me", headers=bearer(mfa_token)).status_code == 401

    # Completing the TOTP challenge yields real tokens.
    code = pyotp.TOTP(secret).now()
    done = client.post("/api/v1/auth/mfa/verify",
                       json={"mfa_token": mfa_token, "code": code})
    assert done.status_code == 200
    access = done.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=bearer(access)).status_code == 200


def test_recovery_code_logs_in_and_is_single_use(client, migrate_engine):
    _, codes = _enroll(client, migrate_engine)
    recovery = codes[0]

    mfa_token = login(client, "boss@acme.com")["mfa_token"]
    first = client.post("/api/v1/auth/mfa/verify",
                        json={"mfa_token": mfa_token, "code": recovery})
    assert first.status_code == 200

    # Same recovery code cannot be reused.
    mfa_token2 = login(client, "boss@acme.com")["mfa_token"]
    second = client.post("/api/v1/auth/mfa/verify",
                         json={"mfa_token": mfa_token2, "code": recovery})
    assert second.status_code == 401


def test_wrong_totp_rejected(client, migrate_engine):
    _enroll(client, migrate_engine)
    mfa_token = login(client, "boss@acme.com")["mfa_token"]
    r = client.post("/api/v1/auth/mfa/verify",
                    json={"mfa_token": mfa_token, "code": "000000"})
    assert r.status_code == 401
