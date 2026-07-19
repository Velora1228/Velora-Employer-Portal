"""Dataset versioning + supervised training on labels: reproducible content
hash, out-of-time split, class gates, and a registered shadow model whose
training_data_snapshot_ref points at the dataset."""
import datetime

import pytest
from sqlalchemy import select, text

from App.Core.enums import ModelKind, ModelStatus, UserRole
from App.Core.errors import ValidationError
from App.Db.models import TrainingDataset, TrainingDatasetMember
from App.Db.session import tenant_session
from App.Services import (
    dataset_service,
    engine_service,
    label_service,
    request_service,
    settlement_service,
)
from App.Services.Training import pipeline
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)

FAR_FUTURE = datetime.date.today() + datetime.timedelta(days=400)


def _su():
    return principal_for(UserRole.SUPER_ADMIN, None)


def _portfolio(migrate_engine, n_good=3, n_bad=3):
    """A company with n_good fully-repaid and n_bad defaulted advances."""
    cid = make_company_with_policy(migrate_engine)
    eids = []
    for i in range(n_good + n_bad):
        e = make_employee(migrate_engine, cid, "E%d" % i)
        set_employee(migrate_engine, e, net_salary=20000)
        eids.append(e)
    good, bad = [], []
    with tenant_session(cid) as db:
        hr = principal_for(UserRole.HR_MANAGER, cid)
        fin = principal_for(UserRole.FINANCE_OFFICER, cid)
        for i, e in enumerate(eids):
            req = request_service.create_request(
                db, hr, {"employee_id": str(e), "requested_amount": 3000,
                         "requested_period_months": 3})
            rec = engine_service.assess(db, hr, req)
            rec = request_service.decide(db, fin, req.id, {"action": "approve"})
            if i < n_good:
                settlement_service.post_payment(
                    db, fin, rec.id, amount=float(rec.final_amount))
                good.append(rec.id)
            else:
                bad.append(rec.id)
    return cid, good, bad


def _generate_and_build(cid, split_at=None):
    with tenant_session(cid, is_super_admin=True) as db:
        label_service.generate(db, FAR_FUTURE)
        dataset = dataset_service.build(
            db, _su(), split_at=split_at or (FAR_FUTURE + datetime.timedelta(days=1)))
        return dataset.id


def test_dataset_manifest_counts_and_balance(app_engine, migrate_engine):
    cid, good, bad = _portfolio(migrate_engine, n_good=3, n_bad=2)
    with tenant_session(cid, is_super_admin=True) as db:
        label_service.generate(db, FAR_FUTURE)
        d = dataset_service.build(db, _su(),
                                  split_at=FAR_FUTURE + datetime.timedelta(days=1))
        assert d.n_total == 5
        assert d.n_good == 3 and d.n_bad == 2
        assert d.status == "sealed"
        assert d.content_hash and len(d.content_hash) == 64
        members = dataset_service.members(db, d.id)
        assert len(members) == 5


def test_content_hash_is_reproducible(app_engine, migrate_engine):
    cid, good, bad = _portfolio(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        label_service.generate(db, FAR_FUTURE)
        split = FAR_FUTURE + datetime.timedelta(days=1)
        d1 = dataset_service.build(db, _su(), split_at=split, dataset_label="ds-1")
        d2 = dataset_service.build(db, _su(), split_at=split, dataset_label="ds-2")
        assert d1.content_hash == d2.content_hash  # same inputs -> same hash


def test_out_of_time_split(app_engine, migrate_engine):
    cid, good, bad = _portfolio(migrate_engine, n_good=2, n_bad=2)
    # Backdate two decisions to before the split boundary.
    split_at = datetime.date.today() - datetime.timedelta(days=10)
    backdated = (good[:1] + bad[:1])
    with migrate_engine.begin() as conn:
        for rid in backdated:
            conn.execute(text("UPDATE recommendations SET human_decision_at = :d "
                              "WHERE id = :i"),
                         {"d": datetime.datetime(2020, 1, 1), "i": str(rid)})
    with tenant_session(cid, is_super_admin=True) as db:
        label_service.generate(db, FAR_FUTURE)
        d = dataset_service.build(db, _su(), split_at=split_at)
        assert d.n_train == 2   # the two backdated (before split)
        assert d.n_validation == 2
        train = dataset_service.members(db, d.id, split="train")
        assert {m.recommendation_id for m in train} == set(backdated)


def test_train_on_dataset_registers_shadow_model(app_engine, migrate_engine):
    cid, good, bad = _portfolio(migrate_engine, n_good=3, n_bad=3)
    dataset_id = _generate_and_build(cid)
    with tenant_session(cid, is_super_admin=True) as db:
        mv = pipeline.train_on_dataset(db, _su(), dataset_id)
        assert mv.model_kind == ModelKind.TRAINED_GLOBAL
        assert mv.status == ModelStatus.SHADOW
        assert mv.training_data_snapshot_ref == "dataset:%s" % dataset_id
        assert mv.metrics_json["method"] == "supervised"
        assert mv.metrics_json["n_good"] == 3 and mv.metrics_json["n_bad"] == 3
        assert 0.0 <= mv.metrics_json["train_auc"] <= 1.0


def test_min_class_gate_refuses_one_sided_data(app_engine, migrate_engine):
    cid, good, bad = _portfolio(migrate_engine, n_good=3, n_bad=0)
    with tenant_session(cid, is_super_admin=True) as db:
        label_service.generate(db, FAR_FUTURE)
        # Only good labels -> build refuses (no bad class).
        with pytest.raises(ValidationError):
            dataset_service.build(db, _su(),
                                  split_at=FAR_FUTURE + datetime.timedelta(days=1))


def test_trained_scorecard_serves(app_engine, migrate_engine):
    """The registered labeled scorecard is loadable and scores a vector."""
    from App.Services import scoring_service
    cid, good, bad = _portfolio(migrate_engine, n_good=3, n_bad=3)
    dataset_id = _generate_and_build(cid)
    with tenant_session(cid, is_super_admin=True) as db:
        mv = pipeline.train_on_dataset(db, _su(), dataset_id)
        vec = {"tenure_months": 24, "net_salary": 20000, "advance_to_net_ratio": 0.1}
        result = scoring_service.score(vec, model_version=mv)
        assert 0.0 <= result.probability_of_repayment <= 1.0
