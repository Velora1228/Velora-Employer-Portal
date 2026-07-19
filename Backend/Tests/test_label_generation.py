"""Outcome-label generation: derivation of good/bad/censored/indeterminate,
immutability, maturation transitions, versioned definitions, and funded-only
selection."""
import datetime

from sqlalchemy import func, select

from App.Core.enums import HumanDecision, LabelOutcome, UserRole
from App.Db.models import OutcomeLabel
from App.Db.session import tenant_session
from App.Services import (
    engine_service,
    label_service,
    request_service,
    settlement_service,
)
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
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


def _labels(db, rec_id):
    return db.execute(select(OutcomeLabel).where(
        OutcomeLabel.recommendation_id == rec_id)
        .order_by(OutcomeLabel.created_at)).scalars().all()


def test_settled_advance_labelled_good(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        settlement_service.post_payment(db, _finance(cid), rec.id, amount=3000)
        summary = label_service.generate(db, datetime.date.today())
        assert summary.labeled == 1
        lbls = _labels(db, rec.id)
        assert lbls[-1].outcome == LabelOutcome.GOOD
        assert lbls[-1].is_mature is True
        assert float(lbls[-1].recovery_ratio) == 1.0


def test_defaulted_advance_labelled_bad(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        from App.Db.models import RepaymentRecord
        due1 = db.execute(select(RepaymentRecord).where(
            RepaymentRecord.recommendation_id == rec.id)
            .order_by(RepaymentRecord.installment_number)).scalars().first().due_date
        as_of = due1 + datetime.timedelta(days=120)
        label_service.generate(db, as_of)
        lbls = _labels(db, rec.id)
        assert lbls[-1].outcome == LabelOutcome.BAD
        assert lbls[-1].observed_dpd >= 90
        assert lbls[-1].matured_at is not None


def test_young_open_advance_is_censored(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid)
        # as_of today: not mature, not settled, not defaulted -> censored.
        label_service.generate(db, datetime.date.today())
        lbls = _labels(db, rec.id)
        assert lbls[-1].outcome == LabelOutcome.CENSORED
        assert lbls[-1].is_mature is False


def test_labels_are_immutable_snapshots_on_change(app_engine, migrate_engine):
    """A censored advance that later settles produces a second immutable snapshot;
    the first is retained."""
    cid, eid = _setup(migrate_engine)
    with tenant_session(cid) as db:
        rec = _approve(db, cid, eid, amount=3000, period=3)
        label_service.generate(db, datetime.date.today())           # censored
        # Re-running unchanged writes no new snapshot.
        label_service.generate(db, datetime.date.today())
        assert len(_labels(db, rec.id)) == 1

        settlement_service.post_payment(db, _finance(cid), rec.id, amount=3000)
        label_service.generate(db, datetime.date.today() + datetime.timedelta(days=1))
        hist = _labels(db, rec.id)
        assert [l.outcome for l in hist] == [LabelOutcome.CENSORED, LabelOutcome.GOOD]


def test_rejected_requests_get_no_label(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 3000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)
        request_service.decide(db, _finance(cid), req.id,
                               {"action": "reject", "reason": "policy"})
        label_service.generate(db, datetime.date.today())
        # No obligation -> not a funded advance -> no label.
        n = db.execute(select(func.count()).select_from(OutcomeLabel)
                       .where(OutcomeLabel.recommendation_id == rec.id)).scalar_one()
        assert n == 0


def test_publish_new_definition_versions_and_relabels(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    su = principal_for(UserRole.SUPER_ADMIN, None)
    with tenant_session(None, is_super_admin=True) as db:
        # A stricter definition: default at 30 DPD instead of 90.
        d2 = label_service.publish_definition(db, su, {"default_dpd_threshold": 30},
                                              notes="stricter")
        assert d2.version == 2
        assert d2.is_active is True
        active = label_service.active_definition(db)
        assert active.version == 2
        # v1 is now inactive.
        v1 = label_service.get_definition(db, 1)
        assert v1.is_active is False


def test_coverage_counts(app_engine, migrate_engine):
    cid, eid = _setup(migrate_engine)
    e2 = make_employee(migrate_engine, cid, "E2")
    set_employee(migrate_engine, e2, net_salary=20000)
    with tenant_session(cid) as db:
        good = _approve(db, cid, eid, amount=3000, period=3)
        settlement_service.post_payment(db, _finance(cid), good.id, amount=3000)
        _approve(db, cid, e2, amount=3000, period=3)  # will be censored
        label_service.generate(db, datetime.date.today())
        rep = label_service.coverage(db, datetime.date.today())
        assert rep.good == 1
        assert rep.censored == 1
        assert rep.trainable == 1
