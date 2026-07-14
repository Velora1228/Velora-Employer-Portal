"""Password hashing primitives.

Argon2id via argon2-cffi (M1 decision). Kept dependency-light and free of any
DB/session imports so the seed migration can import it without pulling the ORM.
Verification / rehash-on-login logic lands in M2 (auth); M1 only needs hashing
for the seeded bootstrap admin.
"""
from argon2 import PasswordHasher

# Library defaults are already Argon2id with sensible cost params; kept explicit
# so tuning is a one-line change reviewers can see.
_hasher = PasswordHasher()


def hash_password(plaintext: str) -> str:
    return _hasher.hash(plaintext)


def verify_password(stored_hash: str, plaintext: str) -> bool:
    from argon2.exceptions import VerifyMismatchError

    try:
        return _hasher.verify(stored_hash, plaintext)
    except VerifyMismatchError:
        return False


def needs_rehash(stored_hash: str) -> bool:
    return _hasher.check_needs_rehash(stored_hash)
