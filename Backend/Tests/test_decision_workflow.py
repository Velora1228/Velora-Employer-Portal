"""Human decision & override: approve / modify / reject, obligation creation,
repayment materialization, and policy-gated overrides."""
import datetime

import pytest
from sqlalchemy import func, select

from App.Core.enums import HumanDecision, RequestStatus, UserRole
from App.Core.errors import ConflictError, PermissionDenied, ValidationError
from App.Db.models import FinancialObligation, RepaymentRecord
from App.Db.session import tenant_session
from App.Services import engine_service, policy_service, request_service
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def _finance(cid):
    return principal_for(UserRole.FINANCE_OFFICER, cid)


def _ready(db, cid, eid, amount=3000, period=3):
    hr = principal_for(UserRole.HR_MANAGER, cid)
    req = request_service.create_request(
        db, hr, {"employee_id": str(eid), "requested_amount": amount,
                 "requested_period_months": period})
    return req, engine_service.assess(db, hr, req)


def _setup(migrate_engine, net=20000):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=net)
    return cid, eid


def test_approve_creates_obligation_and_schedule(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        req, rec = _ready(db, cid, eid, amount=3000, period=3)
        out = request_service.decide(db, _finance(cid), req.id, {"action": "approve"})
        assert out.status == RequestStatus.APPROVED
        assert out.human_decision == HumanDecision.APPROVED
        assert out.override_flag is False
        assert float(out.final_amount) == 3000.0 and out.final_period_months == 3
        assert req.status == RequestStatus.APPROVED

        ob = db.execute(select(FinancialObligation).where(
            FinancialObligation.source_recommendation_id == rec.id)).scalar_one()
        assert ob.obligation_type.value == "prior_advance"
        assert float(ob.outstanding_balance) == 3000.0
        assert float(ob.monthly_deduction) == 1000.0

        installments = db.execute(select(RepaymentRecord).where(
            RepaymentRecord.recommendation_id == rec.id)
            .order_by(RepaymentRecord.installment_number)).scalars().all()
        assert len(installments) == 3
        assert sum(float(i.amount_due) for i in installments) == 3000.0
        assert all(i.status.value == "scheduled" for i in installments)
        assert installments[0].due_date > datetime.date.today()


def test_reject_requires_reason_and_creates_no_obligation(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        req, rec = _ready(db, cid, eid)
        with pytest.raises(ValidationError):
            request_service.decide(db, _finance(cid), req.id, {"action": "reject"})
        out = request_service.decide(
            db, _finance(cid), req.id, {"action": "reject", "reason": "policy exception"})
        assert out.status == RequestStatus.REJECTED
        assert out.human_decision == HumanDecision.REJECTED
        n = db.execute(select(func.count()).select_from(FinancialObligation)
                       .where(FinancialObligation.source_recommendation_id == rec.id)
                       ).scalar_one()
        assert n == 0


def test_modify_downward_is_not_an_override(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        req, rec = _ready(db, cid, eid, amount=3000, period=3)
        out = request_service.decide(db, _finance(cid), req.id, {
            "action": "modify", "final_amount": 2000, "final_period_months": 3,
            "reason": "reduce exposure"})
        assert out.status == RequestStatus.MODIFIED_APPROVED
        assert out.human_decision == HumanDecision.MODIFIED
        assert out.override_flag is False
        assert float(out.final_amount) == 2000.0


def test_modify_upward_is_an_override_allowed_for_finance(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        req, rec = _ready(db, cid, eid, amount=3000, period=3)
        out = request_service.decide(db, _finance(cid), req.id, {
            "action": "modify", "final_amount": 9000, "final_period_months": 3,
            "reason": "hardship override"})
        assert out.override_flag is True
        assert float(out.final_amount) == 9000.0
        assert out.decision_reason == "hardship override"


def test_override_denied_when_policy_restricts_role(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        # restrict overrides to company_admin only
        admin = principal_for(UserRole.COMPANY_ADMIN, cid)
        policy_service.publish_policy(db, admin, {
            "manual_override": {"allowed_roles": ["company_admin"], "requires_reason": True}})
        req, rec = _ready(db, cid, eid, amount=3000, period=3)
        with pytest.raises(PermissionDenied):
            request_service.decide(db, _finance(cid), req.id, {
                "action": "modify", "final_amount": 9000, "final_period_months": 3,
                "reason": "attempted override"})


def test_cannot_decide_twice(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        req, rec = _ready(db, cid, eid)
        request_service.decide(db, _finance(cid), req.id, {"action": "approve"})
        with pytest.raises(ConflictError):
            request_service.decide(db, _finance(cid), req.id, {"action": "approve"})


def test_not_eligible_request_cannot_be_decided(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000,
                 date_of_joining=datetime.date.today())  # tenure 0 -> not eligible
    with tenant_session(cid) as db:
        req, rec = _ready(db, cid, eid)
        assert rec.status == RequestStatus.NOT_ELIGIBLE
        with pytest.raises(ConflictError):
            request_service.decide(db, _finance(cid), req.id, {"action": "reject",
                                                               "reason": "n/a"})
