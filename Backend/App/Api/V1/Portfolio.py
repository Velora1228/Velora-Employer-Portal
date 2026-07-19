"""Employer portfolio analytics endpoints (/api/v1/portfolio).

Read-only, RLS-confined to the caller's tenant, and never touching protected
characteristics. Available to employer roles (hr/finance/company_admin) and
compliance via ``portfolio:read``.
"""
import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission
from App.Schemas.portfolio import (
    Concentration,
    DelinquencyBuckets,
    EarlyWarning,
    PortfolioSummary,
    RepaymentPerformance,
    RollRateList,
    TrendList,
    VintageList,
)
from App.Services import portfolio_service

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.get("/summary", response_model=PortfolioSummary)
def summary(caller: Caller = Depends(require(Permission.PORTFOLIO_READ)),
            as_of: Optional[datetime.date] = Query(None)):
    return PortfolioSummary(**portfolio_service.summary(caller.db, as_of))


@router.get("/delinquency", response_model=DelinquencyBuckets)
def delinquency(caller: Caller = Depends(require(Permission.PORTFOLIO_READ))):
    return DelinquencyBuckets(**portfolio_service.delinquency_buckets(caller.db))


@router.get("/vintage", response_model=VintageList)
def vintage(caller: Caller = Depends(require(Permission.PORTFOLIO_READ))):
    return VintageList(items=portfolio_service.vintage_analysis(caller.db))


@router.get("/roll-rates", response_model=RollRateList)
def roll_rates(caller: Caller = Depends(require(Permission.PORTFOLIO_READ)),
               from_date: Optional[datetime.date] = Query(None),
               to_date: Optional[datetime.date] = Query(None)):
    return RollRateList(items=portfolio_service.roll_rates(
        caller.db, from_date=from_date, to_date=to_date))


@router.get("/trends", response_model=TrendList)
def trends(caller: Caller = Depends(require(Permission.PORTFOLIO_READ))):
    return TrendList(items=portfolio_service.trends(caller.db))


@router.get("/concentration", response_model=Concentration)
def concentration(caller: Caller = Depends(require(Permission.PORTFOLIO_READ))):
    return Concentration(**portfolio_service.concentration(caller.db))


@router.get("/early-warning", response_model=EarlyWarning)
def early_warning(caller: Caller = Depends(require(Permission.PORTFOLIO_READ)),
                  as_of: Optional[datetime.date] = Query(None)):
    return EarlyWarning(**portfolio_service.early_warning(caller.db, as_of))


@router.get("/repayment-performance", response_model=RepaymentPerformance)
def repayment_performance(caller: Caller = Depends(require(Permission.PORTFOLIO_READ))):
    return RepaymentPerformance(**portfolio_service.repayment_performance(caller.db))
