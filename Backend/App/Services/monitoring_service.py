"""Outcome monitoring: deterministic threshold checks that persist alerts.

``evaluate_thresholds(as_of)`` reads the delinquency projection and label coverage
in scope and raises append-only ``outcome_alerts`` when a portfolio-health metric
breaches its threshold (default rate, first-payment-default rate, censored-label
share). No daemon — an operator (or a scheduled job) triggers it with an explicit
``as_of``. Findings persist for a dashboard/audit trail and are logged through the
monitoring delivery seam (a real notifier can be swapped in without touching this).
"""
import dataclasses
import datetime
import logging
import uuid
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from App.Db.models import AdvanceDelinquency, OutcomeAlert
from App.Services import label_service

logger = logging.getLogger("velora.monitoring")

# Default thresholds (config-not-code candidates; kept as module defaults for now).
DEFAULT_THRESHOLDS = {
    "default_rate": 0.15,
    "first_payment_default_rate": 0.10,
    "censored_share": 0.80,
}


@dataclasses.dataclass
class Alert:
    alert_type: str
    severity: str
    metric: str
    value: float
    threshold: float
    detail: Dict[str, object]


def _portfolio_signals(db: Session, company_id: uuid.UUID) -> Dict[str, float]:
    rows = list(db.execute(
        select(AdvanceDelinquency).where(AdvanceDelinquency.company_id == company_id)
    ).scalars().all())
    n = len(rows)
    if n == 0:
        return {"n": 0, "default_rate": 0.0, "first_payment_default_rate": 0.0}
    defaulted = sum(1 for r in rows if r.ever_defaulted)
    fpd = sum(1 for r in rows if r.first_payment_default)
    return {"n": n, "default_rate": defaulted / n,
            "first_payment_default_rate": fpd / n}


def _company_ids(db: Session, company_id: Optional[uuid.UUID]) -> List[uuid.UUID]:
    if company_id is not None:
        return [company_id]
    return list(db.execute(
        select(AdvanceDelinquency.company_id).distinct()).scalars().all())


def evaluate_thresholds(
    db: Session, as_of: datetime.date, *,
    company_id: Optional[uuid.UUID] = None,
    thresholds: Optional[Dict[str, float]] = None,
) -> List[OutcomeAlert]:
    """Check each in-scope tenant against thresholds; persist + return alerts."""
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    persisted: List[OutcomeAlert] = []
    for cid in _company_ids(db, company_id):
        signals = _portfolio_signals(db, cid)
        if signals["n"] == 0:
            continue
        found: List[Alert] = []
        if signals["default_rate"] > th["default_rate"]:
            found.append(Alert("portfolio_default_rate", "critical", "default_rate",
                               round(signals["default_rate"], 4), th["default_rate"],
                               {"n_advances": signals["n"]}))
        if signals["first_payment_default_rate"] > th["first_payment_default_rate"]:
            found.append(Alert("first_payment_default_rate", "warning",
                               "first_payment_default_rate",
                               round(signals["first_payment_default_rate"], 4),
                               th["first_payment_default_rate"], {"n_advances": signals["n"]}))
        cov = label_service.coverage(db, as_of, company_id=cid)
        total = cov.mature + cov.censored
        if total > 0:
            censored_share = cov.censored / total
            if censored_share > th["censored_share"]:
                found.append(Alert("label_coverage_low", "info", "censored_share",
                                   round(censored_share, 4), th["censored_share"],
                                   {"censored": cov.censored, "mature": cov.mature}))

        for a in found:
            row = OutcomeAlert(
                company_id=cid, as_of=as_of, alert_type=a.alert_type,
                severity=a.severity, metric=a.metric, value=a.value,
                threshold=a.threshold, detail_json=a.detail)
            db.add(row)
            persisted.append(row)
            logger.warning("outcome alert [%s] company=%s %s=%.4f > %.4f",
                           a.severity, cid, a.metric, a.value, a.threshold)
    db.flush()
    return persisted


def list_alerts(
    db: Session, *, company_id: Optional[uuid.UUID] = None, limit: int = 100,
) -> List[OutcomeAlert]:
    stmt = select(OutcomeAlert)
    if company_id is not None:
        stmt = stmt.where(OutcomeAlert.company_id == company_id)
    return list(db.execute(
        stmt.order_by(OutcomeAlert.created_at.desc()).limit(limit)).scalars().all())
