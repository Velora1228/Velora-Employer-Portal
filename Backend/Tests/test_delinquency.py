"""Delinquency recompute: deterministic DPD buckets, cadence-independent
worst-DPD/default facts, terminal states, idempotency, and roll transitions."""
import datetime

from sqlalchemy import func, select

from App.Core.enums import DelinquencyState, UserRole
from App.Db.models import (
    AdvanceDelinquency,
    DelinquencyTransition,
    RepaymentRecord,
)
from App.Db.session import tenant_session
from App.Services import (
    delinquency_service,
    engine_service,
    request_service,
    settlement_service,
)
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    principal_for,
    set_employee,
)


def _finance(cid):
    return principal_for(UserRole.FINANCE_OFFICER, cid)


def _approve(db, cid, eid, amount=3000, period=3):
    hr = principal_for(UserRole.HR_MANAGER, cid)
    req = request_service.create_request(
        db, hr, {"employee_id": str(eid), "requested_amount": amount,
                 "requested_period_months": period})
    engine_service.assess(db, hr, req)
    return request_service.decide(db, _finance(cid), req.id, {"action": "approve"})


def _setup(migrate_engine, net=20000):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=net)
    return cid, eid


def _schedule(db, rec_id):
    return db.execute(select(RepaymentRecord).where(
        RepaymentRecord.recommendation_id == rec_id)
        .order_by(RepaymentRecord.installment_number)).scalars().all()


def _transitions(db, rec_id):
    return db.execute(select(func.count()).select_from(DelinquencyTransition)
                      .where(DelinquencyTransition.recommendation_id == rec_id)).scalar_one()


def test_not_yet_due_is_current(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid)
        # as_of before the first due date -> current, no delinquency.
        summary = delinquency_service.recompute(db, datetime.date.today())
        assert summary.evaluated == 1
        st = delinquency_service.state_for(db, rec.id)
        assert st.delinquency_state == DelinquencyState.CURRENT
        assert st.days_past_due == 0
        assert st.ever_defaulted is False


def test_unpaid_advance_becomes_delinquent_and_defaults(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        rows = _schedule(db, rec.id)
        # 120 days past the first due date -> deep delinquency + default.
        as_of = rows[0].due_date + datetime.timedelta(days=120)
        delinquency_service.recompute(db, as_of)
        st = delinquency_service.state_for(db, rec.id)
        assert st.delinquency_state == DelinquencyState.DPD_90_PLUS
        assert st.days_past_due >= 90
        assert st.missed_installments >= 1
        assert st.ever_defaulted is True
        assert st.entered_default_at is not None
        # Past-due unpaid installments are stamped 'missed'.
        assert any(r.status.value == "missed" for r in _schedule(db, rec.id))


def test_full_repayment_is_settled(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=3000)
        delinquency_service.recompute(db, datetime.date.today())
        st = delinquency_service.state_for(db, rec.id)
        assert st.delinquency_state == DelinquencyState.SETTLED
        assert st.settled_at is not None
        assert st.ever_defaulted is False


def test_write_off_is_terminal(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid)
        admin = principal_for(UserRole.COMPANY_ADMIN, cid)
        settlement_service.write_off(db, admin, rec.id, reason="uncollectable")
        delinquency_service.recompute(db, datetime.date.today())
        st = delinquency_service.state_for(db, rec.id)
        assert st.delinquency_state == DelinquencyState.WRITTEN_OFF


def test_worst_dpd_is_cadence_independent(app_engine, migrate_engine):
    """A single-installment advance paid 100 days late is recorded as having
    defaulted even though, by the time we recompute, it is fully settled — the
    default fact does not depend on when recompute ran."""
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=1)
        due = _schedule(db, rec.id)[0].due_date
        late_date = due + datetime.timedelta(days=100)
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=3000,
                                        effective_date=late_date)
        delinquency_service.recompute(db, late_date + datetime.timedelta(days=1))
        st = delinquency_service.state_for(db, rec.id)
        assert st.delinquency_state == DelinquencyState.SETTLED  # currently cured
        assert st.worst_dpd >= 100                                # but was 100 DPD
        assert st.ever_defaulted is True


def test_first_payment_default_flag(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        due1 = _schedule(db, rec.id)[0].due_date
        delinquency_service.recompute(db, due1 + datetime.timedelta(days=45))
        st = delinquency_service.state_for(db, rec.id)
        assert st.first_payment_default is True


def test_recompute_idempotent_no_duplicate_transitions(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid)
        as_of = _schedule(db, rec.id)[0].due_date + datetime.timedelta(days=40)
        delinquency_service.recompute(db, as_of)
        n1 = _transitions(db, rec.id)
        delinquency_service.recompute(db, as_of)  # same as_of again
        n2 = _transitions(db, rec.id)
        assert n1 == n2 == 1  # one transition (None -> dpd bucket), no duplicate


def test_roll_forward_records_transition(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid)
        due1 = _schedule(db, rec.id)[0].due_date
        delinquency_service.recompute(db, due1 + datetime.timedelta(days=10))  # dpd_1_29
        delinquency_service.recompute(db, due1 + datetime.timedelta(days=40))  # dpd_30_59
        states = db.execute(select(DelinquencyTransition.to_state)
                            .where(DelinquencyTransition.recommendation_id == rec.id)
                            .order_by(DelinquencyTransition.created_at)).scalars().all()
        assert states[-1] == DelinquencyState.DPD_30_59
        assert len(states) >= 2


def test_ops_recompute_requires_super_admin(client, migrate_engine):
    cid, eid = _setup(migrate_engine)
    make_user(migrate_engine, cid, "fin@co.com", "finance_officer")
    make_user(migrate_engine, None, "super@velora.io", "super_admin")
    body = {"as_of": str(datetime.date.today())}

    denied = client.post("/api/v1/ops/delinquency/recompute",
                         headers=bearer(access_for(client, "fin@co.com")), json=body)
    assert denied.status_code == 403

    ok = client.post("/api/v1/ops/delinquency/recompute",
                     headers=bearer(access_for(client, "super@velora.io")), json=body)
    assert ok.status_code == 200, ok.text
    assert "evaluated" in ok.json()
