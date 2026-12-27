"""Integration test configuration for PostgreSQL-backed API tests."""

from __future__ import annotations

import os

import pytest


@pytest.fixture(autouse=True)
def _require_postgres(postgres_test_url: str | None) -> None:
    if not postgres_test_url and not os.environ.get("SAGE_TEST_DATABASE_URL"):
        pytest.skip("Requires PostgreSQL (testcontainers or SAGE_TEST_DATABASE_URL)")
