"""Typed application errors + uniform HTTP problem responses.

Services raise these transport-agnostic errors; a single set of FastAPI handlers
(registered in ``Main.py``) renders them as consistent JSON. Auth errors are
intentionally generic (``code``/``message`` reveal nothing that aids user
enumeration or credential probing).

Note: ``mfa_required`` and ``password_reset_required`` are NOT errors — they are
successful (HTTP 200) login outcomes returned in the response body by the auth
service, so they live in the auth schemas, not here.
"""
from typing import Any, Dict, Optional


class AppError(Exception):
    """Base class for expected, client-facing failures."""

    status_code: int = 400
    code: str = "error"

    def __init__(self, message: str = "", *, details: Optional[Dict[str, Any]] = None):
        self.message = message or self.__class__.__name__
        self.details = details or {}
        super().__init__(self.message)


class AuthenticationError(AppError):
    status_code = 401
    code = "authentication_failed"


class InvalidToken(AppError):
    status_code = 401
    code = "invalid_token"


class PermissionDenied(AppError):
    status_code = 403
    code = "permission_denied"


class AccountLocked(AppError):
    status_code = 423
    code = "account_locked"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class RateLimited(AppError):
    status_code = 429
    code = "rate_limited"


class ScoringUnavailable(AppError):
    status_code = 503
    code = "scoring_unavailable"


def register_exception_handlers(app) -> None:
    """Attach handlers that render AppError (and token errors) as JSON."""
    from fastapi import Request
    from fastapi.responses import JSONResponse

    from App.Core.jwt import TokenError

    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError):  # noqa: ANN001
        body: Dict[str, Any] = {"error": {"code": exc.code, "message": exc.message}}
        if exc.details:
            body["error"]["details"] = exc.details
        return JSONResponse(status_code=exc.status_code, content=body)

    @app.exception_handler(TokenError)
    async def _handle_token_error(_: Request, exc: TokenError):  # noqa: ANN001
        # Invalid/expired signed tokens are an auth failure, never a 500.
        return JSONResponse(
            status_code=401,
            content={"error": {"code": "invalid_token", "message": "invalid or expired token"}},
        )
