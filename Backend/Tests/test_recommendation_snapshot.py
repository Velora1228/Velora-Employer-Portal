"""The frozen decision-time snapshot: every recommendation references its exact
model version + policy version and stores a reproducible feature record."""
from sqlalchemy import select

from App.Core.enums import UserRole
from App.Db.models import PolicyRules, RecommendationFeatures
from App.Db.session import tenant_session
from App.Services import engine_service, request_service, scoring_service
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def test_snapshot_is_frozen_and_references_versions(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 2000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)

        # references the active model + active policy versions
        active_policy = db.execute(
            select(PolicyRules).where(PolicyRules.is_active.is_(True))
        ).scalar_one()
        active_model = scoring_service.active_model_version(db)
        assert rec.policy_rules_id == active_policy.id
        assert rec.model_version_id == active_model.id

        snap = db.execute(
            select(RecommendationFeatures).where(
                RecommendationFeatures.recommendation_id == rec.id)
        ).scalar_one()
        assert snap.monitor_excluded_asserted is True
        assert snap.feature_lib_version == "m4.feature-lib.v1"
        assert snap.feature_vector["net_salary"] == 5000.0
        assert snap.policy_inputs["policy_version"] == active_policy.version
        assert "employee" in snap.provenance


def test_reassessing_a_request_conflicts(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 2000,
                     "requested_period_months": 3})
        engine_service.assess(db, hr, req)
        import pytest
        from App.Core.errors import ConflictError
        with pytest.raises(ConflictError):
            engine_service.assess(db, hr, req)
