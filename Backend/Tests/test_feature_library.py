"""The feature library contract: the scorecard feature schema stays a subset of
what feature_service actually produces (golden), excludes protected fields, and
validates scorecards."""
import datetime
import decimal
import uuid

import pytest

from App.Core.enums import EmployeeStatus, EmploymentType
from App.Core.errors import ValidationError
from App.Db.models import Employee, PolicyRules
from App.Services import feature_library, feature_service


def _employee():
    e = Employee(
        id=uuid.uuid4(), company_id=uuid.uuid4(), employee_external_id="E1",
        date_of_joining=datetime.date(2020, 1, 1),
        employment_type=EmploymentType.FULL_TIME, status=EmployeeStatus.ACTIVE,
        net_salary=decimal.Decimal("5000"), gross_salary=decimal.Decimal("6000"),
        probation_status=False, notice_flag=False)
    e.updated_at = datetime.datetime.now(datetime.timezone.utc)
    return e


def _policy():
    return PolicyRules(
        company_id=uuid.uuid4(), version=1, is_active=True,
        effective_from=datetime.datetime.now(datetime.timezone.utc),
        max_advance_amount=decimal.Decimal("50000"), max_advance_pct_of_salary=0.5,
        min_tenure_months=6, max_repayment_period_months=6,
        max_deduction_pct_of_disposable_income=0.3, max_concurrent_advances=1)


def test_scorecard_features_are_subset_of_produced_vector():
    bundle = feature_service.assemble_features(
        employee=_employee(), requested_amount=1000, requested_period_months=3,
        obligations=[], company=None, policy=_policy())
    assert set(feature_library.SCORECARD_FEATURES) <= set(bundle.feature_vector.keys())


def test_scorecard_features_exclude_protected():
    assert feature_library.MONITOR_FIELDS.isdisjoint(feature_library.SCORECARD_FEATURES)


def test_recompute_from_raw_matches_assemble():
    kw = dict(employee=_employee(), requested_amount=1000, requested_period_months=3,
              obligations=[], company=None, policy=_policy())
    assert feature_library.recompute_from_raw(**kw).feature_vector == \
        feature_service.assemble_features(**kw).feature_vector


def test_validate_scorecard_accepts_known_features():
    feature_library.validate_scorecard({"intercept": 0.1,
                                        "weights": {"tenure_months": 0.02}})


def test_validate_scorecard_rejects_unknown_and_protected():
    with pytest.raises(ValidationError):
        feature_library.validate_scorecard({"weights": {"made_up_feature": 1.0}})
    with pytest.raises(ValidationError):
        feature_library.validate_scorecard({"weights": {"gender": 1.0}})
