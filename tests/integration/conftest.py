"""Integration test configuration for PostgreSQL-backed API tests."""

from __future__ import annotations

import os

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "/tests/integration/" in str(item.path).replace("\\", "/"):
            item.add_marker(pytest.mark.postgres)


@pytest.fixture(autouse=True)
def _require_postgres(postgres_test_url: str | None) -> None:
    if not postgres_test_url and not os.environ.get("SAGE_TEST_DATABASE_URL"):
        pytest.fail(
            "PostgreSQL is required for integration tests "
            "(set SAGE_TEST_DATABASE_URL or run with testcontainers)"
        )
