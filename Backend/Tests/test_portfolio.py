"""Employer portfolio analytics: summary math, delinquency buckets, vintage,
repayment performance, monitor-exclusion, and tenant RLS isolation."""
import datetime

from sqlalchemy import text

from App.Core.enums import UserRole
from App.Db.session import tenant_session
from App.Services import (
    delinquency_service,
    engine_service,
    portfolio_service,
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


def _book(migrate_engine, n_good=2, n_bad=2, dept="engineering"):
    cid = make_company_with_policy(migrate_engine)
    with tenant_session(cid) as db:
        hr = principal_for(UserRole.HR_MANAGER, cid)
        fin = principal_for(UserRole.FINANCE_OFFICER, cid)
        for i in range(n_good + n_bad):
            e = make_employee(migrate_engine, cid, "E%d" % i)
            set_employee(migrate_engine, e, net_salary=20000, department=dept)
            req = request_service.create_request(
                db, hr, {"employee_id": str(e), "requested_amount": 3000,
                         "requested_period_months": 3})
            rec = engine_service.assess(db, hr, req)
            rec = request_service.decide(db, fin, req.id, {"action": "approve"})
            if i < n_good:
                settlement_service.post_payment(db, fin, rec.id,
                                                amount=float(rec.final_amount))
    return cid


def test_summary_reflects_exposure_and_defaults(app_engine, migrate_engine):
    cid = _book(migrate_engine, n_good=2, n_bad=2)
    with tenant_session(cid, is_super_admin=True) as db:
        delinquency_service.recompute(db, FAR_FUTURE, company_id=cid)
    with tenant_session(cid) as db:
        s = portfolio_service.summary(db, FAR_FUTURE)
        assert s["funded_advances"] == 4
        assert s["active_advances"] == 2          # 2 repaid closed, 2 outstanding
        assert s["outstanding_exposure"] == 6000.0
        assert s["default_rate"] == 0.5           # 2 of 4 defaulted
        assert s["on_time_repayment_rate"] is not None


def test_delinquency_buckets_and_repayment_performance(app_engine, migrate_engine):
    cid = _book(migrate_engine, n_good=2, n_bad=2)
    with tenant_session(cid, is_super_admin=True) as db:
        delinquency_service.recompute(db, FAR_FUTURE, company_id=cid)
    with tenant_session(cid) as db:
        buckets = portfolio_service.delinquency_buckets(db)
        assert buckets["total"] == 4
        assert buckets["buckets"]["settled"]["count"] == 2
        assert buckets["buckets"]["dpd_90_plus"]["count"] == 2
        rp = portfolio_service.repayment_performance(db)
        assert rp["paid"] >= 6  # 2 good advances x 3 installments


def test_vintage_and_concentration(app_engine, migrate_engine):
    cid = _book(migrate_engine, n_good=2, n_bad=2, dept="finance")
    with tenant_session(cid, is_super_admin=True) as db:
        delinquency_service.recompute(db, FAR_FUTURE, company_id=cid)
    with tenant_session(cid) as db:
        vintage = portfolio_service.vintage_analysis(db)
        assert sum(c["count"] for c in vintage) == 4
        conc = portfolio_service.concentration(db)
        assert "finance" in conc["by_department"]
        assert conc["by_department"]["finance"] == 6000.0


def test_portfolio_runs_without_monitor_access(app_engine, migrate_engine):
    """Portfolio analytics must not depend on protected characteristics: they run
    in a plain tenant session that cannot read employee_monitor_attributes."""
    cid = _book(migrate_engine, n_good=1, n_bad=1)
    # seed a monitor row that the portfolio must never surface
    eid = make_employee(migrate_engine, cid, "MON")
    with migrate_engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO employee_monitor_attributes (company_id, employee_id, gender) "
            "VALUES (:c, :e, 'x')"), {"c": str(cid), "e": str(eid)})
    with tenant_session(cid) as db:  # no compliance access_context
        # monitor table is invisible here...
        visible = db.execute(text("SELECT count(*) FROM employee_monitor_attributes")
                             ).scalar_one()
        assert visible == 0
        # ...yet portfolio analytics compute fine (no dependency on it).
        s = portfolio_service.summary(db)
        assert s["funded_advances"] == 2


def test_portfolio_is_tenant_isolated(app_engine, migrate_engine):
    cid_a = _book(migrate_engine, n_good=2, n_bad=1)
    cid_b = _book(migrate_engine, n_good=1, n_bad=0)
    with tenant_session(cid_b) as db:
        s = portfolio_service.summary(db)
        assert s["funded_advances"] == 1  # only tenant B's book, never A's
