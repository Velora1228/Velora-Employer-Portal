"""Employer portfolio analytics DTOs (M6 Phase 6).

Several endpoints return open-shaped aggregates (vintage curves, roll-rate
matrices, trend series, concentration) that are naturally dynamic; those use
generic JSON containers. The headline summary is typed."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class PortfolioSummary(BaseModel):
    as_of: str
    active_advances: int
    employees_with_advances: int
    outstanding_exposure: float
    total_disbursed: float
    funded_advances: int
    average_advance_size: float
    default_rate: Optional[float] = None
    write_off_rate: Optional[float] = None
    on_time_repayment_rate: Optional[float] = None
    delinquency_distribution: Dict[str, int]


class DelinquencyBuckets(BaseModel):
    buckets: Dict[str, Dict[str, Any]]
    total: int


class RepaymentPerformance(BaseModel):
    installments: int
    paid: int
    on_time_rate: Optional[float] = None
    missed: int
    partial: int
    avg_days_to_pay: Optional[float] = None


class EarlyWarning(BaseModel):
    as_of: str
    first_payment_default_rate: Optional[float] = None
    delinquent_advances: int
    recent_defaults_30d: int
    total_tracked: int


class VintageList(BaseModel):
    items: List[Dict[str, Any]]


class RollRateList(BaseModel):
    items: List[Dict[str, Any]]


class TrendList(BaseModel):
    items: List[Dict[str, Any]]


class Concentration(BaseModel):
    by_department: Dict[str, float]
    by_employment_type: Dict[str, float]
    top_exposures: List[Dict[str, Any]]
