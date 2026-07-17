"""JWT signing/verification key material.

Decision A: asymmetric signing. FastAPI (this service) holds the private key and
signs tokens; every other service (e.g. the M5 ML service) verifies using the
public key only and never sees the secret. EdDSA (Ed25519) is primary; RS256 is
a drop-in fallback — both are PEM-based, so switching is a config change.

Keys are resolved lazily (not at import time) so that:
  * verify-only consumers can run with only a public key, and
  * tooling that never mints tokens (some migrations, offline scripts) doesn't
    fail just because a private key isn't present.

Key source precedence: inline PEM env var (``VELORA_JWT_PRIVATE_KEY`` /
``VELORA_JWT_PUBLIC_KEY``) first, then the configured file path. This lets
production inject keys from a secret manager while dev uses git-ignored files.
"""
import functools
from dataclasses import dataclass
from typing import Optional

from App.Core.config import settings


class KeyConfigError(RuntimeError):
    """Raised when required key material is missing or unreadable."""


def _read_pem(inline: Optional[str], path: Optional[str]) -> Optional[str]:
    if inline:
        return inline
    if path:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return fh.read()
        except OSError:
            return None
    return None


@dataclass(frozen=True)
class KeyMaterial:
    """The active signing/verification keys plus their JWT metadata."""

    algorithm: str
    kid: str
    private_pem: Optional[str]
    public_pem: Optional[str]

    def require_signing_key(self) -> str:
        """Return the private PEM, or raise if this process cannot sign."""
        if not self.private_pem:
            raise KeyConfigError(
                "No JWT private key configured. Set VELORA_JWT_PRIVATE_KEY or "
                "VELORA_JWT_PRIVATE_KEY_PATH (this service must hold the signing key)."
            )
        return self.private_pem

    def require_verify_key(self) -> str:
        """Return the public PEM, or raise if verification is impossible."""
        if not self.public_pem:
            raise KeyConfigError(
                "No JWT public key configured. Set VELORA_JWT_PUBLIC_KEY or "
                "VELORA_JWT_PUBLIC_KEY_PATH."
            )
        return self.public_pem


@functools.lru_cache(maxsize=1)
def get_key_material() -> KeyMaterial:
    """Load and cache the configured key material.

    Cached for the process lifetime; key rotation is a restart (or a future
    JWKS-backed reload keyed by ``kid``).
    """
    return KeyMaterial(
        algorithm=settings.jwt_algorithm,
        kid=settings.jwt_kid,
        private_pem=_read_pem(settings.jwt_private_key, settings.jwt_private_key_path),
        public_pem=_read_pem(settings.jwt_public_key, settings.jwt_public_key_path),
    )


def reset_key_cache() -> None:
    """Clear the cached key material (tests / rotation)."""
    get_key_material.cache_clear()
