"""Unit tests for the JWT codec (no DB, no HTTP)."""
import time

import jwt as pyjwt
import pytest

from App.Core import jwt as tokens
from App.Core.config import settings
from App.Core.keys import get_key_material


def test_mint_and_verify_roundtrip():
    tok = tokens.mint("user-123", tokens.ACCESS, 60, extra={"role": "employee"})
    claims = tokens.verify(tok, expected_type=tokens.ACCESS)
    assert claims["sub"] == "user-123"
    assert claims["typ"] == tokens.ACCESS
    assert claims["role"] == "employee"
    assert claims["iss"] == settings.jwt_issuer
    assert claims["aud"] == settings.jwt_audience


def test_wrong_expected_type_rejected():
    tok = tokens.mint("u", tokens.MFA, 60)
    with pytest.raises(tokens.TokenInvalid):
        tokens.verify(tok, expected_type=tokens.ACCESS)


def test_expired_token_rejected():
    # Expire well beyond the configured clock-skew leeway.
    tok = tokens.mint("u", tokens.ACCESS, -(settings.jwt_leeway + 60))
    with pytest.raises(tokens.TokenExpired):
        tokens.verify(tok)


def test_reserved_claims_cannot_be_spoofed():
    tok = tokens.mint("real", tokens.ACCESS, 60, extra={"sub": "attacker", "typ": "mfa"})
    claims = tokens.verify(tok, expected_type=tokens.ACCESS)
    assert claims["sub"] == "real"
    assert claims["typ"] == tokens.ACCESS


def test_tampered_signature_rejected():
    tok = tokens.mint("u", tokens.ACCESS, 60)
    head, payload, sig = tok.split(".")
    forged = ".".join([head, payload, sig[:-2] + ("aa" if sig[-2:] != "aa" else "bb")])
    with pytest.raises(tokens.TokenInvalid):
        tokens.verify(forged)


def test_alg_none_rejected():
    # Classic downgrade attack: unsigned token must never be accepted.
    forged = pyjwt.encode(
        {"sub": "u", "typ": tokens.ACCESS, "iss": settings.jwt_issuer,
         "aud": settings.jwt_audience, "iat": int(time.time()),
         "exp": int(time.time()) + 60},
        key="",
        algorithm="none",
    )
    with pytest.raises(tokens.TokenError):
        tokens.verify(forged)


def test_wrong_audience_rejected():
    km = get_key_material()
    bad = pyjwt.encode(
        {"sub": "u", "typ": tokens.ACCESS, "iss": settings.jwt_issuer,
         "aud": "some-other-service", "iat": int(time.time()),
         "exp": int(time.time()) + 60},
        km.require_signing_key(),
        algorithm=km.algorithm,
    )
    with pytest.raises(tokens.TokenInvalid):
        tokens.verify(bad)
