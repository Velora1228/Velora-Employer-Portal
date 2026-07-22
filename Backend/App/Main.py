"""FastAPI application factory.

Wires middleware (request-id, security headers), the uniform error handlers from
``Core.errors``, and the v1 router. Run locally with:

    uvicorn App.Main:app --reload

CORS is DEVELOPMENT-ONLY. In production the frontend is served same-origin
behind a reverse proxy (``/api/*`` -> this API, everything else -> the Next
app), so the browser makes no cross-origin request and no CORS layer is mounted.
The ``CORSMiddleware`` is added only when ``VELORA_CORS_ALLOW_ORIGINS`` is
non-empty (local dev, where the Next dev server and this API are on different
ports). See ``Core.config.cors_allow_origins``.
"""
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from App.Api.V1.Router import api_router
from App.Core.config import settings
from App.Core.errors import register_exception_handlers


def create_app() -> FastAPI:
    app = FastAPI(
        title="Velora API",
        version="0.2.0",  # M2 — auth / API foundation
        description="Velora decision-support platform — authentication & RBAC layer.",
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-Id", uuid.uuid4().hex)
        response = await call_next(request)
        # Correlation + baseline security headers (TLS/HSTS handled at the edge).
        response.headers["X-Request-Id"] = request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    # CORS — mounted ONLY in development (when origins are explicitly configured).
    # An empty allow-list means the middleware is never added, so production has
    # no CORS layer at all. Credentials are required for the httpOnly refresh
    # cookie flow; browsers forbid credentials with a wildcard origin, so origins
    # are always an explicit list.
    if settings.cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allow_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Request-Id"],
        )

    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
