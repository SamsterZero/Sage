"""Mandatory PostgreSQL integration tests for remediation findings."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sage.api.app import create_app
from sage.core.config import Settings
from sage.core.security import new_id, utc_now_iso
from sage.domain.entities import AgentArtifact, AgentExecution, AnalysisRun, Project
from sage.domain.enums import (
    AgentName,
    AnalysisStage,
    ArtifactCreator,
    ArtifactStatus,
    ArtifactType,
    ExecutionStatus,
    RunStatus,
)
from sage.storage.postgres.connection import PostgresDatabaseManager
from sage.storage.postgres.repos import PostgresModelConfigRepository, PostgresProjectRepository
from sage.storage.postgres.workflow_repos import (
    PostgresAgentArtifactRepository,
    PostgresAgentExecutionRepository,
    PostgresAnalysisRunRepository,
)


def test_seed_defaults_updates_persisted_default_ollama_endpoint(
    tmp_path: Path, postgres_test_url: str
) -> None:
    db = PostgresDatabaseManager(postgres_test_url)
    try:
        db.migrate()
        db.seed_defaults(Settings(data_dir=tmp_path, ollama_endpoint="http://localhost:11434"))
        models = PostgresModelConfigRepository(db)
        initial = models.get_default()
        assert initial is not None
        assert initial.endpoint == "http://localhost:11434"

        # Switching to container endpoint updates the persisted default Ollama row
        db.seed_defaults(Settings(data_dir=tmp_path, ollama_endpoint="http://ollama:11434"))
        updated = models.get_default()
        assert updated is not None
        assert updated.endpoint == "http://ollama:11434"
    finally:
        db.close()


def test_lifespan_closes_db_when_migration_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, postgres_test_url: str
) -> None:
    closed = {"called": False}
    orig_close = PostgresDatabaseManager.close

    def _spy_close(self: PostgresDatabaseManager) -> None:
        closed["called"] = True
        orig_close(self)

    def _boom(self: PostgresDatabaseManager) -> list[str]:
        raise RuntimeError("migration failed")

    monkeypatch.setattr(PostgresDatabaseManager, "close", _spy_close)
    monkeypatch.setattr(PostgresDatabaseManager, "migrate", _boom)

    app = create_app(Settings(data_dir=tmp_path, database_url=postgres_test_url))
    with pytest.raises(RuntimeError, match="migration failed"), TestClient(app):
        pass
    assert closed["called"] is True


def test_concurrent_artifact_version_allocation_and_transaction_rollback(
    postgres_test_url: str,
) -> None:
    db = PostgresDatabaseManager(postgres_test_url, min_size=2, max_size=8)
    try:
        db.migrate()
        ts = utc_now_iso()
        proj = PostgresProjectRepository(db).create(
            Project(id=new_id(), workspace_id=None, name="Concurrent", created_at=ts, updated_at=ts)
        )
        run = PostgresAnalysisRunRepository(db).create(
            AnalysisRun(
                id=new_id(),
                project_id=proj.id,
                status=RunStatus.RUNNING,
                current_stage=AnalysisStage.PROBLEM_ANALYSIS,
                created_at=ts,
                updated_at=ts,
            )
        )
        exe = PostgresAgentExecutionRepository(db).create(
            AgentExecution(
                id=new_id(),
                run_id=run.id,
                agent_name=AgentName.PROBLEM_ANALYST,
                stage=AnalysisStage.PROBLEM_ANALYSIS,
                attempt=1,
                status=ExecutionStatus.RUNNING,
                model_snapshot={},
                started_at=ts,
            ),
            input_artifact_ids=[],
        )

        artifacts = PostgresAgentArtifactRepository(db)

        def _write_one(_: int) -> int:
            art = artifacts.create_next_version(
                AgentArtifact(
                    id=new_id(),
                    execution_id=exe.id,
                    artifact_type=ArtifactType.PROBLEM_BRIEF,
                    version=1,
                    created_by=ArtifactCreator.AGENT,
                    schema_version="1.0",
                    content={"ok": True},
                    status=ArtifactStatus.PENDING_APPROVAL,
                    created_at=utc_now_iso(),
                )
            )
            return art.version

        with ThreadPoolExecutor(max_workers=6) as pool:
            versions = sorted(pool.map(_write_one, range(6)))
        assert versions == [1, 2, 3, 4, 5, 6]

        # Transaction rollback leaves no partial rows
        with pytest.raises(RuntimeError, match="abort"), db.transaction() as conn:
            conn.execute(
                "INSERT INTO workspaces (id, name, slug, created_at, updated_at) "
                "VALUES (%s, 'Rolled Back', 'rolled-back', %s, %s)",
                (new_id(), ts, ts),
            )
            raise RuntimeError("abort")

        with db.connection() as conn:
            row = conn.execute("SELECT id FROM workspaces WHERE slug = 'rolled-back'").fetchone()
            assert row is None
    finally:
        db.close()


def test_optional_hierarchy_and_cross_workspace_validation(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        # Standalone client (no workspace)
        cl = client.post("/api/v1/clients", json={"name": "Independent Client"})
        assert cl.status_code == 201
        standalone_client_id = cl.json()["id"]
        assert cl.json()["workspace_id"] is None

        # Standalone project (no workspace, no client)
        pr = client.post("/api/v1/projects", json={"name": "Independent Project"})
        assert pr.status_code == 201
        standalone_proj_id = pr.json()["id"]
        assert pr.json()["workspace_id"] is None
        assert pr.json()["client_id"] is None

        # Reparent client into a workspace and project into that client
        ws1 = client.post("/api/v1/workspaces", json={"name": "WS One", "slug": "ws-one"}).json()
        ws2 = client.post("/api/v1/workspaces", json={"name": "WS Two", "slug": "ws-two"}).json()

        moved_cl = client.patch(
            f"/api/v1/clients/{standalone_client_id}",
            json={"workspace_id": ws1["id"]},
        )
        assert moved_cl.status_code == 200
        assert moved_cl.json()["workspace_id"] == ws1["id"]

        # Cross-workspace project reparenting rejected (422)
        bad_move = client.patch(
            f"/api/v1/projects/{standalone_proj_id}",
            json={"workspace_id": ws2["id"], "client_id": standalone_client_id},
        )
        assert bad_move.status_code == 422

        # Cross-workspace MOM transcript ingestion rejected (422)
        bad_mom = client.post(
            "/api/v1/integrations/mom/ingest",
            json={
                "transcript_markdown": "# Meeting\nAction items",
                "workspace_id": ws2["id"],
                "client_id": standalone_client_id,
            },
        )
        assert bad_mom.status_code == 422


def test_retry_failed_run_resumes_at_current_stage(tmp_path: Path, postgres_test_url: str) -> None:
    app = create_app(Settings(data_dir=tmp_path, database_url=postgres_test_url))
    with TestClient(app) as client:
        proj = client.post("/api/v1/projects", json={"name": "Retry Test"}).json()
        run = client.post(f"/api/v1/projects/{proj['id']}/analyses", json={}).json()

        # Queued run cannot be retried yet
        assert client.post(f"/api/v1/analyses/{run['id']}/retry").status_code == 422

        # Simulate failure at solution_design (stage 2)
        db = PostgresDatabaseManager(postgres_test_url)
        try:
            PostgresAnalysisRunRepository(db).update_state(
                run["id"],
                RunStatus.FAILED,
                AnalysisStage.SOLUTION_DESIGN,
                error_message="Provider error (timeout): request timed out",
            )
        finally:
            db.close()

        retried = client.post(f"/api/v1/analyses/{run['id']}/retry")
        assert retried.status_code == 200
        body = retried.json()
        assert body["id"] == run["id"]
        assert body["status"] == "queued"
        assert body["current_stage"] == "solution_design"
        assert body["error_message"] is None
