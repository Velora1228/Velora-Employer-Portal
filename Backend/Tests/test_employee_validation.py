"""Unit tests for the shared employee validation core (no DB)."""
import datetime
import decimal

import pytest

from App.Core.errors import ValidationError
from App.Services import employee_validation as ev


def _fields(errors):
    return {e.field for e in errors}


def test_valid_create_normalizes_types():
    raw = {
        "employee_external_id": "  E-100 ",
        "date_of_joining": "2024-01-15",
        "employment_type": "full_time",
        "gross_salary": "5000.50",
        "probation_status": "yes",
    }
    out, errors = ev.collect(raw, partial=False)
    assert errors == []
    assert out["employee_external_id"] == "E-100"
    assert out["date_of_joining"] == datetime.date(2024, 1, 15)
    assert out["employment_type"].value == "full_time"
    assert out["gross_salary"] == decimal.Decimal("5000.50")
    assert out["probation_status"] is True


def test_missing_required_fields_on_create():
    out, errors = ev.collect({"job_role": "Analyst"}, partial=False)
    assert _fields(errors) == {"employee_external_id", "date_of_joining", "employment_type"}


def test_partial_update_skips_missing_required():
    out, errors = ev.collect({"department": "Finance"}, partial=True)
    assert errors == []
    assert out == {"department": "Finance"}


def test_invalid_enum_and_date_and_number():
    raw = {
        "employee_external_id": "E1",
        "date_of_joining": "15-01-2024",  # wrong format
        "employment_type": "intern",       # not a valid type
        "gross_salary": "abc",
    }
    out, errors = ev.collect(raw, partial=False)
    assert {"date_of_joining", "employment_type", "gross_salary"} <= _fields(errors)


def test_unknown_field_rejected():
    out, errors = ev.collect(
        {"employee_external_id": "E1", "date_of_joining": "2024-01-01",
         "employment_type": "contract", "salary": "9999"}, partial=False)
    assert "salary" in _fields(errors)


def test_cross_field_dates_and_salary():
    raw = {
        "employee_external_id": "E1",
        "date_of_joining": "2024-06-01",
        "employment_type": "contract",
        "contract_end_date": "2024-01-01",  # before joining
        "gross_salary": "1000",
        "net_salary": "2000",               # exceeds gross
    }
    out, errors = ev.collect(raw, partial=False)
    assert {"contract_end_date", "net_salary"} <= _fields(errors)


def test_negative_salary_rejected():
    out, errors = ev.collect(
        {"employee_external_id": "E1", "date_of_joining": "2024-01-01",
         "employment_type": "full_time", "gross_salary": "-5"}, partial=False)
    assert "gross_salary" in _fields(errors)


def test_validate_or_raise_raises_structured_422():
    with pytest.raises(ValidationError) as exc:
        ev.validate_or_raise({"job_role": "x"}, partial=False)
    assert exc.value.status_code == 422
    assert "errors" in exc.value.details
