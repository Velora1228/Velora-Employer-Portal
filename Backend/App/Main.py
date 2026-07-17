"""FastAPI application factory.

Wires middleware (request-id, security headers), the uniform error handlers from
``Core.errors``, and the v1 router. Run locally with:

    uvicorn App.Main:app --reload
"""
import uuid

from fastapi import FastAPI, Request

from App.Api.V1.Router import api_router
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

    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
