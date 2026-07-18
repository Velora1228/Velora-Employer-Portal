"""Feature assembly: derived math, provenance, and the [MONITOR] exclusion
invariant (protected characteristics can never become model inputs)."""
import datetime
import decimal
import uuid

import pytest

from App.Core.enums import (
    EmployeeStatus,
    EmploymentType,
    ObligationStatus,
    ObligationType,
)
from App.Db.models import Employee, FinancialObligation, PolicyRules
from App.Services import feature_service


def _policy():
    return PolicyRules(
        company_id=uuid.uuid4(), version=1, is_active=True,
        effective_from=datetime.datetime.now(datetime.timezone.utc),
        max_advance_amount=decimal.Decimal("50000"),
        max_advance_pct_of_salary=0.5,
        min_tenure_months=6,
        max_repayment_period_months=6,
        max_deduction_pct_of_disposable_income=0.3,
        max_concurrent_advances=1,
    )


def _employee(**over):
    e = Employee(
        id=uuid.uuid4(), company_id=uuid.uuid4(), employee_external_id="E1",
        date_of_joining=datetime.date(2020, 1, 1),
        employment_type=EmploymentType.FULL_TIME, status=EmployeeStatus.ACTIVE,
        net_salary=decimal.Decimal("5000"), gross_salary=decimal.Decimal("6000"),
        probation_status=False, notice_flag=False,
    )
    e.updated_at = datetime.datetime.now(datetime.timezone.utc)
    for k, v in over.items():
        setattr(e, k, v)
    return e


def _obligation(monthly, status=ObligationStatus.ACTIVE, otype=ObligationType.PRIOR_ADVANCE):
    return FinancialObligation(
        id=uuid.uuid4(), company_id=uuid.uuid4(), employee_id=uuid.uuid4(),
        obligation_type=otype,
        monthly_deduction=decimal.Decimal(str(monthly)), status=status,
    )


def test_derived_math_and_disposable_income():
    bundle = feature_service.assemble_features(
        employee=_employee(), requested_amount=decimal.Decimal("2000"),
        requested_period_months=3, obligations=[_obligation(500)],
        company=None, policy=_policy(),
    )
    d = bundle.derived_features
    assert d["net_salary"] == 5000.0
    assert d["disposable_income"] == 5000.0
    assert d["existing_monthly_deductions"] == 500.0
    assert d["advance_to_net_ratio"] == pytest.approx(0.4)
    assert d["active_advance_count"] == 1  # a prior_advance counts
    assert d["tenure_months"] >= 24  # joined 2020


def test_emi_reduces_capacity_but_is_not_a_concurrent_advance():
    # An EMI reduces repayment capacity yet does NOT count toward the
    # concurrent-advance limit (only prior Velora advances do).
    bundle = feature_service.assemble_features(
        employee=_employee(), requested_amount=1000, requested_period_months=3,
        obligations=[_obligation(500, otype=ObligationType.EMI)],
        company=None, policy=_policy(),
    )
    assert bundle.derived_features["existing_monthly_deductions"] == 500.0
    assert bundle.derived_features["active_advance_count"] == 0


def test_closed_obligations_are_ignored():
    bundle = feature_service.assemble_features(
        employee=_employee(), requested_amount=1000, requested_period_months=3,
        obligations=[_obligation(500, status=ObligationStatus.CLOSED)],
        company=None, policy=_policy(),
    )
    assert bundle.derived_features["existing_monthly_deductions"] == 0.0
    assert bundle.derived_features["active_advance_count"] == 0


def test_horizon_from_contract_end():
    today = datetime.date.today()
    end = datetime.date(today.year + 1, today.month, today.day)
    bundle = feature_service.assemble_features(
        employee=_employee(contract_end_date=end), requested_amount=1000,
        requested_period_months=3, obligations=[], company=None, policy=_policy(),
    )
    assert 11 <= bundle.feature_vector["employment_horizon_months"] <= 12


def test_missing_salary_falls_back_and_notes_reason():
    bundle = feature_service.assemble_features(
        employee=_employee(net_salary=None), requested_amount=1000,
        requested_period_months=3, obligations=[], company=None, policy=_policy(),
    )
    # falls back to gross (6000)
    assert bundle.feature_vector["net_salary"] == 6000.0
    assert any("net_salary missing" in r for r in bundle.reasons)


def test_monitor_fields_never_in_feature_vector():
    bundle = feature_service.assemble_features(
        employee=_employee(), requested_amount=1000, requested_period_months=3,
        obligations=[], company=None, policy=_policy(),
    )
    assert bundle.monitor_excluded is True
    assert feature_service.MONITOR_FIELDS.isdisjoint(bundle.feature_vector.keys())


def test_assertion_trips_if_protected_field_leaks():
    with pytest.raises(AssertionError):
        feature_service._assert_no_monitor_fields({"gender": "x", "tenure_months": 12})


def test_policy_snapshot_recorded():
    bundle = feature_service.assemble_features(
        employee=_employee(), requested_amount=1000, requested_period_months=3,
        obligations=[], company=None, policy=_policy(),
    )
    assert bundle.policy_inputs["policy_version"] == 1
    assert bundle.policy_inputs["max_deduction_pct_of_disposable_income"] == 0.3
    assert bundle.feature_lib_version == feature_service.FEATURE_LIB_VERSION
