"""Password strength policy + a minimal reuse check.

Policy only — Argon2 hashing lives in ``security.py``. The reuse check compares
against the *current* stored hash (there is no password-history table in M2
scope), which blocks the most common mistake: "changing" a password to the same
value. A dedicated history table can extend this later without changing callers.
"""
from typing import List, Optional

from App.Core.security import verify_password

MIN_LENGTH = 12
# A tiny denylist of obviously-bad choices; a full breached-password check is a
# later enhancement (offline k-anonymity lookup).
_COMMON = frozenset(
    {"password", "password1", "changeme", "letmein", "welcome", "admin123", "qwerty123"}
)


class WeakPasswordError(ValueError):
    """Raised when a password fails policy. Carries the human-readable reasons."""

    def __init__(self, reasons: List[str]):
        self.reasons = reasons
        super().__init__("; ".join(reasons))


def validate(password: str, *, email: Optional[str] = None) -> None:
    """Raise ``WeakPasswordError`` if the password violates policy."""
    reasons: List[str] = []
    if len(password) < MIN_LENGTH:
        reasons.append("must be at least %d characters" % MIN_LENGTH)
    lowered = password.lower()
    if lowered in _COMMON:
        reasons.append("is too common")
    if email and email.strip().lower() in lowered:
        reasons.append("must not contain your email address")
    classes = [
        any(c.islower() for c in password),
        any(c.isupper() for c in password),
        any(c.isdigit() for c in password),
        any(not c.isalnum() for c in password),
    ]
    if sum(classes) < 3:
        reasons.append(
            "must include at least three of: lowercase, uppercase, digit, symbol"
        )
    if reasons:
        raise WeakPasswordError(reasons)


def is_reuse(new_password: str, current_hash: Optional[str]) -> bool:
    """True if ``new_password`` matches the current stored hash."""
    if not current_hash:
        return False
    return verify_password(current_hash, new_password)
