"""Security invariant: the engine path never lets protected characteristics
become model inputs — even when the employee HAS monitor attributes on file."""
from sqlalchemy import text

from App.Core.enums import UserRole
from App.Services import engine_service, feature_service, request_service
from App.Db.session import tenant_session
from Tests.conftest import (
    make_company_with_policy,
    make_employee,
    principal_for,
    set_employee,
)


def test_monitor_attributes_never_enter_feature_vector(app_engine, migrate_engine):
    cid = make_company_with_policy(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    set_employee(migrate_engine, eid, net_salary=5000)
    # Populate the quarantined protected-characteristics row for this employee.
    with migrate_engine.begin() as c:
        c.execute(text(
            "INSERT INTO employee_monitor_attributes "
            "(company_id, employee_id, gender, age_band, marital_status, "
            " dependents_count, education_level) "
            "VALUES (:c,:e,'female','30-39','married',2,'masters')"),
            {"c": str(cid), "e": str(eid)})

    hr = principal_for(UserRole.HR_MANAGER, cid)
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, hr, {"employee_id": str(eid), "requested_amount": 2000,
                     "requested_period_months": 3})
        rec = engine_service.assess(db, hr, req)

        from sqlalchemy import select
        from App.Db.models import RecommendationFeatures
        snap = db.execute(
            select(RecommendationFeatures).where(
                RecommendationFeatures.recommendation_id == rec.id)
        ).scalar_one()

        # None of the protected field NAMES appear as feature keys...
        assert feature_service.MONITOR_FIELDS.isdisjoint(snap.feature_vector.keys())
        # ...and none of the protected VALUES leak into the serialized snapshot.
        blob = str(snap.feature_vector) + str(snap.derived_features)
        for val in ("female", "30-39", "married", "masters"):
            assert val not in blob
        assert snap.monitor_excluded_asserted is True
