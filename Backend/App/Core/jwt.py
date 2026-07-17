"""JWT codec — mint and verify the short-lived, signed token types.

Three token *types* are JWTs, each usable only for its purpose (``typ`` claim,
checked on decode, prevents cross-use — e.g. replaying a reset token as an
access token):

* ``access``  — 15-min resource credential carrying the caller's identity.
* ``mfa``     — 5-min token that authorizes only ``POST /auth/mfa/verify``.
* ``reset``   — 10-min token that authorizes only ``POST /auth/password/change``.

Refresh tokens are deliberately NOT JWTs: they are opaque, DB-backed, and
rotating (see ``Services/auth_service``), which is what makes revocation and
reuse-detection possible.

This module is a pure codec over the configured key material — no DB, no HTTP.
Verification pins the algorithm (rejecting ``alg:none`` and alg-confusion) and
validates issuer/audience/expiry with a small clock-skew leeway.
"""
import time
import uuid
from typing import Any, Dict, Optional

import jwt as _pyjwt

from App.Core.config import settings
from App.Core.keys import get_key_material


# ---- token types ------------------------------------------------------------
ACCESS = "access"
MFA = "mfa"
RESET = "reset"


class TokenError(Exception):
    """Base class for any token verification failure."""


class TokenExpired(TokenError):
    pass


class TokenInvalid(TokenError):
    pass


def mint(
    subject: str,
    token_type: str,
    ttl_seconds: int,
    *,
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    """Sign a token of ``token_type`` for ``subject`` valid for ``ttl_seconds``."""
    km = get_key_material()
    now = int(time.time())
    claims: Dict[str, Any] = {
        "sub": subject,
        "typ": token_type,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "nbf": now,
        "exp": now + ttl_seconds,
        "jti": uuid.uuid4().hex,
    }
    if extra:
        # Reserved claims cannot be overridden by callers.
        for reserved in ("sub", "typ", "iss", "aud", "iat", "nbf", "exp", "jti"):
            extra.pop(reserved, None)
        claims.update(extra)
    return _pyjwt.encode(
        claims,
        km.require_signing_key(),
        algorithm=km.algorithm,
        headers={"kid": km.kid},
    )


def verify(token: str, *, expected_type: Optional[str] = None) -> Dict[str, Any]:
    """Verify signature/claims and return the payload, or raise ``TokenError``.

    Pins the algorithm to the configured one (no ``alg:none``/confusion),
    requires ``iss``/``aud``/``exp``, and — when ``expected_type`` is given —
    enforces the ``typ`` claim so a token minted for one purpose cannot be
    replayed for another.
    """
    km = get_key_material()
    try:
        payload = _pyjwt.decode(
            token,
            km.require_verify_key(),
            algorithms=[km.algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            leeway=settings.jwt_leeway,
            options={"require": ["exp", "iat", "sub", "typ", "iss", "aud"]},
        )
    except _pyjwt.ExpiredSignatureError as exc:
        raise TokenExpired("token expired") from exc
    except _pyjwt.InvalidTokenError as exc:
        raise TokenInvalid(str(exc) or "invalid token") from exc

    if expected_type is not None and payload.get("typ") != expected_type:
        raise TokenInvalid(
            "wrong token type: expected %r, got %r" % (expected_type, payload.get("typ"))
        )
    return payload
