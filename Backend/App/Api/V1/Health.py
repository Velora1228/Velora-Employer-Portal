"""Liveness / readiness probes (/api/v1/health)."""
from fastapi import APIRouter
from sqlalchemy import text

from App.Db.session import engine

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def liveness():
    return {"status": "ok"}


@router.get("/db")
def readiness():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "reachable"}
