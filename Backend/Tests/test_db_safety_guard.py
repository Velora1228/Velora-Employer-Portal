"""Unit tests for the destructive-test-suite safety guard (see conftest).

These are pure-function checks (no DB), so they run even when the suite would
otherwise skip for lack of a database — the guarantee they protect (never
truncate a non-disposable database) must never silently regress.
"""
from Tests.conftest import _database_name, _is_disposable


def test_database_name_extraction():
    assert _database_name(
        "postgresql+psycopg2://u:p@localhost:5432/velora_test"
    ) == "velora_test"
    # Query string is stripped.
    assert _database_name(
        "postgresql+psycopg2://u:p@host/velora_test?sslmode=require"
    ) == "velora_test"
    assert _database_name("") == ""


def test_dev_and_prod_names_are_not_disposable():
    for name in ("velora", "velora_dev", "velora_prod", "production"):
        url = "postgresql+psycopg2://u:p@localhost:5432/%s" % name
        assert _is_disposable(url) is False, name


def test_test_named_databases_are_disposable():
    for name in ("velora_test", "test_velora", "velora_ci_test", "TEST"):
        url = "postgresql+psycopg2://u:p@localhost:5432/%s" % name
        assert _is_disposable(url) is True, name
