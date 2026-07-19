"""Outcome monitoring: deterministic threshold evaluation persists append-only
alerts; alerts are tenant-isolated and immutable."""
import datetime

import pytest
from sqlalchemy import text

from App.Core.enums import UserRole
from App.Db.session import tenant_session
from App.Services import (
    delinquency_service,
    engine_service,
    monitoring_service,
    request_service,
    settlement_service,
)
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)

FAR_FUTURE = datetime.date.today() + datetime.timedelta(days=400)


def _defaulted_portfolio(migrate_engine, n=4):
    """All advances left unpaid -> a 100% default rate once recomputed."""
    cid = make_company_with_policy(migrate_engine)
    with tenant_session(cid) as db:
        hr = principal_for(UserRole.HR_MANAGER, cid)
        fin = principal_for(UserRole.FINANCE_OFFICER, cid)
        for i in range(n):
            e = make_employee(migrate_engine, cid, "E%d" % i)
            set_employee(migrate_engine, e, net_salary=20000)
            req = request_service.create_request(
                db, hr, {"employee_id": str(e), "requested_amount": 3000,
                         "requested_period_months": 3})
            engine_service.assess(db, hr, req)
            request_service.decide(db, fin, req.id, {"action": "approve"})
    return cid


def test_high_default_rate_raises_alert(app_engine, migrate_engine):
    cid = _defaulted_portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        delinquency_service.recompute(db, FAR_FUTURE, company_id=cid)
        alerts = monitoring_service.evaluate_thresholds(db, FAR_FUTURE, company_id=cid)
        types = {a.alert_type for a in alerts}
        assert "portfolio_default_rate" in types
        crit = next(a for a in alerts if a.alert_type == "portfolio_default_rate")
        assert float(crit.value) == 1.0
        assert crit.severity == "critical"


def test_healthy_portfolio_raises_no_default_alert(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    e = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, e, net_salary=20000)
    with tenant_session(cid) as db:
        hr = principal_for(UserRole.HR_MANAGER, cid)
        fin = principal_for(UserRole.FINANCE_OFFICER, cid)
        req = request_service.create_request(
            db, hr, {"employee_id": str(e), "requested_amount": 3000,
                     "requested_period_months": 3})
        engine_service.assess(db, hr, req)
        rec = request_service.decide(db, fin, req.id, {"action": "approve"})
        settlement_service.post_payment(db, fin, rec.id, amount=float(rec.final_amount))
    with tenant_session(cid, is_super_admin=True) as db:
        delinquency_service.recompute(db, datetime.date.today(), company_id=cid)
        alerts = monitoring_service.evaluate_thresholds(db, datetime.date.today(),
                                                        company_id=cid)
        assert all(a.alert_type != "portfolio_default_rate" for a in alerts)


def test_alerts_are_append_only(app_engine, migrate_engine):
    cid = _defaulted_portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        delinquency_service.recompute(db, FAR_FUTURE, company_id=cid)
        alerts = monitoring_service.evaluate_thresholds(db, FAR_FUTURE, company_id=cid)
        aid = alerts[0].id
    with tenant_session(cid) as db:
        with pytest.raises(Exception):
            db.execute(text("UPDATE outcome_alerts SET severity = 'info' WHERE id = :i"),
                       {"i": str(aid)})
