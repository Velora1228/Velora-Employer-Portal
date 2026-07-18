"""Model registry lifecycle: register (shadow) -> promote (single active per
scope) -> retire, scope resolution, and guardrails."""
import pytest
from sqlalchemy import func, select

from App.Core.enums import ModelKind, ModelStatus, UserRole
from App.Core.errors import ConflictError, ValidationError
from App.Db.models import ModelVersion
from App.Db.session import tenant_session
from App.Services import model_registry
from Tests.conftest import make_company, principal_for


def _super():
    return principal_for(UserRole.SUPER_ADMIN, None)


def _active_global_count(db):
    return db.execute(
        select(func.count()).select_from(ModelVersion).where(
            ModelVersion.company_id.is_(None),
            ModelVersion.status == ModelStatus.ACTIVE)
    ).scalar_one()


def test_seeded_heuristic_is_active(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid) as db:
        mv = model_registry.get_active_model(db)
        assert mv.version_label == "heuristic-v0"
        assert mv.model_kind == ModelKind.HEURISTIC


def test_register_enters_as_shadow(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        mv = model_registry.register_model(
            db, _super(), version_label="scorecard-1",
            model_kind=ModelKind.TRAINED_GLOBAL, artifact_uri="file://x.json")
        assert mv.status == ModelStatus.SHADOW
        # registering never disturbs the active model
        assert model_registry.get_active_model(db).version_label == "heuristic-v0"


def test_register_validation(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        with pytest.raises(ValidationError):  # trained needs an artifact
            model_registry.register_model(db, _super(), version_label="t",
                                          model_kind=ModelKind.TRAINED_GLOBAL)
        with pytest.raises(ValidationError):  # heuristic must not have an artifact
            model_registry.register_model(db, _super(), version_label="h2",
                                          model_kind=ModelKind.HEURISTIC,
                                          artifact_uri="file://x")
        with pytest.raises(ConflictError):  # duplicate label
            model_registry.register_model(db, _super(), version_label="heuristic-v0",
                                          model_kind=ModelKind.TRAINED_GLOBAL,
                                          artifact_uri="file://y.json")


def test_promote_retires_incumbent_single_active(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        heuristic = model_registry.get_active_model(db)
        challenger = model_registry.register_model(
            db, _super(), version_label="scorecard-1",
            model_kind=ModelKind.TRAINED_GLOBAL, artifact_uri="file://x.json")
        promoted = model_registry.promote_model(db, _super(), challenger.id)
        assert promoted.status == ModelStatus.ACTIVE
        db.refresh(heuristic)
        assert heuristic.status == ModelStatus.RETIRED
        assert _active_global_count(db) == 1
        assert model_registry.get_active_model(db).id == challenger.id


def test_rollback_via_promote(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        heuristic = model_registry.get_active_model(db)
        challenger = model_registry.register_model(
            db, _super(), version_label="scorecard-1",
            model_kind=ModelKind.TRAINED_GLOBAL, artifact_uri="file://x.json")
        model_registry.promote_model(db, _super(), challenger.id)
        # roll back to the heuristic
        model_registry.promote_model(db, _super(), heuristic.id)
        assert model_registry.get_active_model(db).id == heuristic.id
        assert _active_global_count(db) == 1


def test_cannot_retire_only_active(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        heuristic = model_registry.get_active_model(db)
        with pytest.raises(ConflictError):
            model_registry.retire_model(db, _super(), heuristic.id)


def test_per_company_model_overrides_global(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    other = make_company(migrate_engine)
    with tenant_session(cid, is_super_admin=True) as db:
        company_model = model_registry.register_model(
            db, _super(), version_label="acme-calibrated-1",
            model_kind=ModelKind.TRAINED_CALIBRATED, artifact_uri="file://acme.json",
            company_id=cid)
        model_registry.promote_model(db, _super(), company_model.id)

        # the company sees its own model; global stays the heuristic
        assert model_registry.get_active_model(db, company_id=cid).id == company_model.id
        assert model_registry.get_active_model(db, company_id=other).version_label \
            == "heuristic-v0"
        assert model_registry.get_active_model(db).version_label == "heuristic-v0"
