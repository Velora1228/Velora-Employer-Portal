"""Password hashing + opaque-token hashing primitives.

Argon2id via argon2-cffi (M1 decision) for user passwords. Kept dependency-light
and free of any DB/session imports so the seed migration can import it without
pulling the ORM.

M2 adds:
* ``sha256_hex`` for hashing *high-entropy* opaque secrets (refresh tokens,
  reset tokens, MFA recovery codes). These are 128-bit random values, so a fast
  one-way hash gives preimage resistance without Argon2's per-verify cost — and
  lets us look rows up by an indexed hash column.
* ``dummy_verify`` for constant-time anti-enumeration: run it when a login email
  is unknown so response timing/shape matches the wrong-password path.
"""
import hashlib

from argon2 import PasswordHasher

# Library defaults are already Argon2id with sensible cost params; kept explicit
# so tuning is a one-line change reviewers can see.
_hasher = PasswordHasher()

# A precomputed Argon2 hash of a throwaway value. Verifying a supplied password
# against this (and discarding the result) makes the unknown-user login path cost
# the same as the known-user path. Computed once at import.
_DUMMY_HASH = _hasher.hash("velora-anti-enumeration-dummy")


def hash_password(plaintext: str) -> str:
    return _hasher.hash(plaintext)


def verify_password(stored_hash: str, plaintext: str) -> bool:
    from argon2.exceptions import VerifyMismatchError, VerificationError

    try:
        return _hasher.verify(stored_hash, plaintext)
    except (VerifyMismatchError, VerificationError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    return _hasher.check_needs_rehash(stored_hash)


def dummy_verify(plaintext: str) -> None:
    """Constant-time-ish no-op verify against a dummy hash (anti-enumeration)."""
    from argon2.exceptions import VerifyMismatchError, VerificationError

    try:
        _hasher.verify(_DUMMY_HASH, plaintext)
    except (VerifyMismatchError, VerificationError):
        pass


def sha256_hex(raw: str) -> str:
    """One-way hash for high-entropy opaque tokens (stored, looked up by hash)."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
