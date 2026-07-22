"""CORS is development-only and secure-by-default.

These tests assert the mounting *policy*, not HTTP behavior, so they need no
database — they construct the app under two settings states and inspect the
middleware stack:

  * production (default): ``cors_allow_origins`` empty  -> NO CORSMiddleware
  * development: origins configured                      -> CORSMiddleware mounted
                                                            with credentials + the
                                                            explicit origin

Rationale is documented in Backend/README.md ("CORS & deployment topology"):
production is same-origin behind a reverse proxy, so no CORS layer should exist.
"""
from fastapi.middleware.cors import CORSMiddleware

from App import Main
from App.Core.config import settings


def _cors_middlewares(app):
    return [m for m in app.user_middleware if m.cls is CORSMiddleware]


def test_no_cors_layer_in_production(monkeypatch):
    # Production default: empty allow-list -> middleware never added.
    monkeypatch.setattr(settings, "cors_allow_origins", [])
    app = Main.create_app()
    assert _cors_middlewares(app) == [], "CORS must not be mounted when no origins are configured"


def test_cors_mounted_when_origins_configured(monkeypatch):
    # Development: explicit origin -> middleware mounted, credentials enabled.
    monkeypatch.setattr(settings, "cors_allow_origins", ["http://localhost:3000"])
    app = Main.create_app()
    mws = _cors_middlewares(app)
    assert len(mws) == 1, "exactly one CORSMiddleware should be mounted in dev"

    opts = {**getattr(mws[0], "kwargs", {}), **getattr(mws[0], "options", {})}
    assert opts.get("allow_credentials") is True, "credentials required for the refresh-cookie flow"
    assert "http://localhost:3000" in opts.get("allow_origins", []), "explicit origin must be allowed"
    # Never wildcard-with-credentials (browsers reject it).
    assert opts.get("allow_origins") != ["*"]
