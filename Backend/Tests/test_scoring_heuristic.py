"""Heuristic v0 scoring: determinism, risk direction, confidence, and that every
score references the active (seeded) model version."""
from App.Db.session import tenant_session
from App.Services import scoring_service
from Tests.conftest import make_company


def _model(db):
    return scoring_service.active_model_version(db)


def _strong_profile():
    return {
        "tenure_months": 48, "net_salary": 6000.0, "gross_salary": 7000.0,
        "employment_type": "full_time", "probation": False, "notice": False,
        "employment_horizon_months": None, "advance_to_net_ratio": 0.2,
        "existing_deduction_ratio": 0.0, "active_advance_count": 0,
        "employer_financial_health_flag": "healthy",
        "employer_historical_default_rate": 0.0,
    }


def test_active_model_version_is_seeded_heuristic(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid) as db:
        mv = _model(db)
        assert mv.model_kind.value == "heuristic"
        assert mv.status.value == "active"


def test_strong_profile_scores_low_risk(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid) as db:
        res = scoring_service.score(_strong_profile(), model_version=_model(db))
        assert res.probability_of_repayment >= 0.85
        assert res.risk_score <= 0.15
        assert res.confidence >= 0.8
        assert res.model_version_label == "heuristic-v0"


def test_risky_profile_scores_high_risk(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    risky = _strong_profile()
    risky.update({"notice": True, "probation": True, "tenure_months": 2,
                  "employment_horizon_months": 3, "existing_deduction_ratio": 0.4,
                  "advance_to_net_ratio": 1.2, "active_advance_count": 1,
                  "employment_type": "contract"})
    with tenant_session(cid) as db:
        res = scoring_service.score(risky, model_version=_model(db))
        assert res.probability_of_repayment <= 0.2
        assert res.risk_score >= 0.8
        assert any("notice" in r for r in res.reasons)


def test_scoring_is_deterministic(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid) as db:
        mv = _model(db)
        a = scoring_service.score(_strong_profile(), model_version=mv)
        b = scoring_service.score(_strong_profile(), model_version=mv)
        assert (a.probability_of_repayment, a.risk_score, a.confidence) == \
               (b.probability_of_repayment, b.risk_score, b.confidence)


def test_missing_salary_lowers_confidence(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    thin = _strong_profile()
    thin["net_salary"] = None
    with tenant_session(cid) as db:
        res = scoring_service.score(thin, model_version=_model(db))
        assert res.confidence < 0.6
