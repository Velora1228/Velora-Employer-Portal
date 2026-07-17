"""Unit tests for MFA primitives (no DB, no HTTP)."""
import pyotp
import pytest

from App.Core import mfa


def test_totp_verify_accepts_current_code():
    secret = mfa.generate_secret()
    code = pyotp.TOTP(secret).now()
    assert mfa.verify_totp(secret, code) is True


def test_totp_verify_rejects_wrong_and_empty_code():
    secret = mfa.generate_secret()
    assert mfa.verify_totp(secret, "000000") is False
    assert mfa.verify_totp(secret, "") is False
    assert mfa.verify_totp(secret, "   ") is False


def test_secret_encryption_roundtrip():
    secret = mfa.generate_secret()
    enc = mfa.encrypt_secret(secret)
    assert enc != secret  # actually encrypted
    assert mfa.decrypt_secret(enc) == secret


def test_provisioning_uri_contains_issuer():
    uri = mfa.provisioning_uri(mfa.generate_secret(), "user@example.com")
    assert uri.startswith("otpauth://totp/")
    assert "issuer=Velora" in uri


def test_recovery_codes_unique_and_verifiable():
    codes = mfa.generate_recovery_codes(8)
    assert len(codes) == 8
    assert len(set(codes)) == 8
    h = mfa.hash_recovery_code(codes[0])
    assert mfa.verify_recovery_code(codes[0], h) is True
    assert mfa.verify_recovery_code(codes[1], h) is False


def test_recovery_code_hash_is_case_insensitive():
    codes = mfa.generate_recovery_codes(1)
    h = mfa.hash_recovery_code(codes[0])
    assert mfa.verify_recovery_code(codes[0].upper(), h) is True
