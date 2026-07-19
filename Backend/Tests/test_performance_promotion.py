"""Model performance on out-of-time labels, the evaluation-gated promotion of
loop-trained models, calibration fit, and decision-quality analytics."""
import datetime

import pytest
from sqlalchemy import text

from App.Core.enums import ModelKind, ModelStatus, UserRole
from App.Core.errors import ConflictError
from App.Db.session import tenant_session
from App.Services import (
    dataset_service,
    engine_service,
    label_service,
    model_registry,
    performance_service,
    request_service,
    settlement_service,
)
from App.Services.Training import calibration, pipeline
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)

FAR_FUTURE = datetime.date.today() + datetime.timedelta(days=400)


def _su():
    return principal_for(UserRole.SUPER_ADMIN, None)


def _portfolio(migrate_engine, n_good=4, n_bad=4):
    """Half good (repaid), half bad (defaulted); half of EACH class backdated so
    both the train and validation splits carry both classes."""
    cid = make_company_with_policy(migrate_engine)
    good_recs, bad_recs = [], []
    with tenant_session(cid) as db:
        hr = principal_for(UserRole.HR_MANAGER, cid)
        fin = principal_for(UserRole.FINANCE_OFFICER, cid)
        for i in range(n_good + n_bad):
            e = make_employee(migrate_engine, cid, "E%d" % i)
            set_employee(migrate_engine, e, net_salary=20000)
            req = request_service.create_request(
                db, hr, {"employee_id": str(e), "requested_amount": 3000,
                         "requested_period_months": 3})
            rec = engine_service.assess(db, hr, req)
            rec = request_service.decide(db, fin, req.id, {"action": "approve"})
            if i < n_good:
                settlement_service.post_payment(db, fin, rec.id,
                                                amount=float(rec.final_amount))
                good_recs.append(rec.id)
            else:
                bad_recs.append(rec.id)
    # Backdate the first half of each class into the "train" side of the split.
    backdated = good_recs[: n_good // 2] + bad_recs[: n_bad // 2]
    with migrate_engine.begin() as conn:
        for rid in backdated:
            conn.execute(text("UPDATE recommendations SET human_decision_at = :d "
                              "WHERE id = :i"),
                         {"d": datetime.datetime(2020, 1, 1), "i": str(rid)})
    return cid


def _dataset(db, split_at=None):
    """Build a dataset split at today: backdated decisions -> train, today -> val."""
    label_service.generate(db, FAR_FUTURE)
    return dataset_service.build(db, _su(), split_at=split_at or datetime.date.today())


def test_evaluate_model_reports_metrics(app_engine, migrate_engine):
    cid = _portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        ds = _dataset(db)  # all decisions today -> all validation
        champion = model_registry.get_active_model(db)
        m = performance_service.evaluate_model(db, champion.id, ds.id)
        assert m.metrics["n"] == 4  # validation split (today's decisions)
        assert 0.0 <= float(m.metrics["auc"]) <= 1.0
        assert "reliability" in m.metrics


def test_promotion_blocked_without_passing_evaluation(app_engine, migrate_engine):
    cid = _portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        ds = _dataset(db)
        model = pipeline.train_on_dataset(db, _su(), ds.id)  # loop-trained shadow
        # No evaluation yet -> the registry refuses promotion.
        with pytest.raises(ConflictError):
            model_registry.promote_model(db, _su(), model.id)


def test_evaluation_gate_allows_promotion(app_engine, migrate_engine):
    cid = _portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        ds = _dataset(db)
        model = pipeline.train_on_dataset(db, _su(), ds.id)
        ev = performance_service.create_evaluation(db, _su(), model.id, ds.id)
        assert ev.verdict in ("beats_champion", "inconclusive", "worse", "insufficient_data")
        if ev.passed_gate:
            promoted = model_registry.promote_model(db, _su(), model.id)
            assert promoted.status == ModelStatus.ACTIVE
        else:
            with pytest.raises(ConflictError):
                model_registry.promote_model(db, _su(), model.id)


def test_champion_challenger_side_by_side(app_engine, migrate_engine):
    cid = _portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        ds = _dataset(db)
        model = pipeline.train_on_dataset(db, _su(), ds.id)
        report = performance_service.champion_challenger(db, ds.id, model.id)
        assert "challenger" in report and "baseline" in report
        assert "delta_auc" in report


def test_calibration_fit_registers_calibrated_shadow(app_engine, migrate_engine):
    cid = _portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        ds = _dataset(db)
        base = pipeline.train_on_dataset(db, _su(), ds.id)
        # calibrate on the same labeled split (train has the members here)
        cal = calibration.calibrate_model(db, _su(), base.id, ds.id, split="validation")
        assert cal.model_kind == ModelKind.TRAINED_CALIBRATED
        assert cal.status == ModelStatus.SHADOW
        assert cal.metrics_json["method"] == "platt"


def test_decision_quality_reports_override_analytics(app_engine, migrate_engine):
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
        # an upward modification = override
        request_service.decide(db, fin, req.id, {
            "action": "modify", "final_amount": 9000, "final_period_months": 3,
            "reason": "hardship override"})
    with tenant_session(cid, is_super_admin=True) as db:
        report = performance_service.decision_quality(db, company_id=cid)
        assert report["decided"] == 1
        assert report["overrides"] == 1
        assert report["approval_rate"] == 1.0
