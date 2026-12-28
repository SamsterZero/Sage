"""Pytest session configuration with testcontainers PostgreSQL support."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import psycopg
import pytest


def _ensure_podman_docker_host() -> None:
    if os.environ.get("DOCKER_HOST"):
        return
    uid = os.getuid() if hasattr(os, "getuid") else 1000
    podman_sock = Path(f"/run/user/{uid}/podman/podman.sock")
    if podman_sock.exists():
        os.environ["DOCKER_HOST"] = f"unix://{podman_sock}"
        os.environ.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")


def _normalize_dsn(url: str) -> str:
    return url.replace("postgresql+psycopg2://", "postgresql://").replace(
        "postgresql+psycopg://", "postgresql://"
    )


@pytest.fixture(scope="session")
def postgres_test_url() -> Generator[str | None, None, None]:
    """Provide a live PostgreSQL DSN via SAGE_TEST_DATABASE_URL or testcontainers."""
    # Ensure local .env SAGE_API_KEY does not leak into integration tests.
    os.environ["SAGE_API_KEY"] = ""
    existing = os.environ.get("SAGE_TEST_DATABASE_URL")
    if existing:
        dsn = _normalize_dsn(existing)
        os.environ["SAGE_DATABASE_URL"] = dsn
        yield dsn
        return

    _ensure_podman_docker_host()
    try:
        from testcontainers.community.postgres import PostgresContainer

        container = PostgresContainer("postgres:17-alpine")
        container.start()
    except Exception as exc:
        if os.environ.get("SAGE_ALLOW_SKIP_POSTGRES") == "1":
            yield None
            return
        raise RuntimeError(
            "PostgreSQL test database is unavailable. Set SAGE_TEST_DATABASE_URL or ensure "
            "Docker/Podman is running for testcontainers."
        ) from exc

    try:
        dsn = _normalize_dsn(container.get_connection_url())
        os.environ["SAGE_TEST_DATABASE_URL"] = dsn
        os.environ["SAGE_DATABASE_URL"] = dsn
        yield dsn
    finally:
        container.stop()


@pytest.fixture(autouse=True)
def _clean_postgres_between_tests(request: pytest.FixtureRequest) -> None:
    """Truncate migrated tables between postgres-marked tests so each test starts cleanly."""
    if "postgres" not in request.keywords:
        return
    dsn = request.getfixturevalue("postgres_test_url")
    if not dsn:
        return
    with psycopg.connect(dsn, autocommit=True) as conn:
        exists = conn.execute("SELECT to_regclass('public.workspaces')").fetchone()
        if exists and exists[0] is not None:
            conn.execute(
                "TRUNCATE TABLE workspaces, clients, projects, "
                "model_configurations, agent_model_assignments CASCADE"
            )
