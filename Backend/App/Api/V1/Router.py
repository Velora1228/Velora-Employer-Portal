"""Aggregate all v1 routers under /api/v1."""
from fastapi import APIRouter

from App.Api.V1 import (
    Auth,
    Companies,
    Compliance,
    Employees,
    Health,
    Models,
    Ops,
    Outcomes,
    Policies,
    Portfolio,
    Repayments,
    Requests,
    Users,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(Health.router)
api_router.include_router(Auth.router)
api_router.include_router(Users.router)
api_router.include_router(Companies.router)
api_router.include_router(Policies.router)
api_router.include_router(Employees.router)
api_router.include_router(Requests.router)
api_router.include_router(Repayments.router)
api_router.include_router(Models.router)
api_router.include_router(Compliance.router)
api_router.include_router(Outcomes.router)
api_router.include_router(Portfolio.router)
api_router.include_router(Ops.router)
