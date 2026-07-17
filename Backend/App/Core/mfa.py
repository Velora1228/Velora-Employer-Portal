"""Multi-factor authentication primitives — TOTP + recovery codes.

TOTP (RFC 6238) is the implemented factor. The ``mfa_secret`` is encrypted at
rest with Fernet (key from config) so a database leak alone does not yield
working second factors. Recovery codes are high-entropy and stored only as
SHA-256 hashes (single-use).

A ``method`` seam is reserved for WebAuthn: the login/token model already carries
``amr`` (auth methods), so adding passkeys later does not reshape the flow.
"""
import secrets
from typing import List

import pyotp

from App.Core.config import settings
from App.Core.security import sha256_hex

# Supported factor methods (WebAuthn reserved, not implemented in M2).
METHOD_TOTP = "totp"


class MfaConfigError(RuntimeError):
    """Raised when MFA encryption is requested but no key is configured."""


def _fernet():
    from cryptography.fernet import Fernet

    if not settings.mfa_encryption_key:
        raise MfaConfigError(
            "VELORA_MFA_ENCRYPTION_KEY is not set; cannot encrypt/decrypt mfa_secret."
        )
    return Fernet(settings.mfa_encryption_key.encode("utf-8"))


# ---- TOTP -------------------------------------------------------------------
def generate_secret() -> str:
    """A fresh base32 TOTP secret (plaintext; encrypt before persisting)."""
    return pyotp.random_base32()


def provisioning_uri(secret: str, account_name: str) -> str:
    """otpauth:// URI for authenticator apps / QR encoding."""
    return pyotp.TOTP(secret).provisioning_uri(
        name=account_name, issuer_name=settings.mfa_issuer
    )


def verify_totp(secret: str, code: str) -> bool:
    """Validate a TOTP code, allowing +/-1 step for clock drift."""
    if not code or not code.strip():
        return False
    return pyotp.TOTP(secret).verify(code.strip(), valid_window=1)


# ---- secret encryption at rest ----------------------------------------------
def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("utf-8")).decode("utf-8")


def decrypt_secret(token: str) -> str:
    return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")


# ---- recovery codes ---------------------------------------------------------
def generate_recovery_codes(count: int = None) -> List[str]:
    """Human-friendly one-time recovery codes (returned once, stored hashed)."""
    n = count or settings.mfa_recovery_code_count
    codes = []
    for _ in range(n):
        raw = secrets.token_hex(5)  # 10 hex chars, 40 bits
        codes.append("%s-%s" % (raw[:5], raw[5:]))
    return codes


def hash_recovery_code(code: str) -> str:
    return sha256_hex(code.strip().lower())


def verify_recovery_code(code: str, stored_hash: str) -> bool:
    return secrets.compare_digest(hash_recovery_code(code), stored_hash)
