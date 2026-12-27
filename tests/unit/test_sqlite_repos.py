"""Unit tests for SQLite migrations, connection PRAGMAs, and repositories."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from sage.core.config import Settings
from sage.core.exceptions import ConflictError, ValidationError
from sage.core.security import new_id, utc_now_iso
from sage.domain.entities import (
    Client,
    IntegrationConfiguration,
    ModelConfiguration,
    Project,
    Workspace,
)
from sage.domain.enums import IntegrationType, ProviderType, RuntimeMode
from sage.storage.sqlite.connection import DatabaseManager
from sage.storage.sqlite.repos import (
    SQLiteClientRepository,
    SQLiteIntegrationConfigRepository,
    SQLiteModelConfigRepository,
    SQLiteProjectRepository,
    SQLiteWorkspaceRepository,
)


def _setup_db(tmp_path: Path) -> DatabaseManager:
    db_path = tmp_path / "sage.db"
    db = DatabaseManager(db_path)
    applied = db.migrate()
    assert "001_initial" in applied
    # Idempotent second run
    assert db.migrate() == []
    db.seed_defaults(Settings(data_dir=tmp_path))
    return db


def test_reopened_file_db_enforces_foreign_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "sage.db"
    db1 = DatabaseManager(db_path)
    db1.migrate()

    # Reopen via a brand new DatabaseManager instance
    db2 = DatabaseManager(db_path)
    with db2.session() as conn:
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk == 1

        ts = utc_now_iso()
        conn.execute(
            "INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at) "
            "VALUES ('ws-1', 'W1', 'w1', 0, ?, ?), ('ws-2', 'W2', 'w2', 0, ?, ?)",
            (ts, ts, ts, ts),
        )
        conn.execute(
            "INSERT INTO clients (id, workspace_id, name, created_at, updated_at) "
            "VALUES ('c-1', 'ws-1', 'C1', ?, ?)",
            (ts, ts),
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO projects "
                "(id, workspace_id, client_id, name, status, created_at, updated_at) "
                "VALUES ('p-bad', 'ws-2', 'c-1', 'Bad', 'active', ?, ?)",
                (ts, ts),
            )


def test_workspace_client_project_repos_and_cascade(tmp_path: Path) -> None:
    db = _setup_db(tmp_path)
    ws_repo = SQLiteWorkspaceRepository(db)
    client_repo = SQLiteClientRepository(db)
    proj_repo = SQLiteProjectRepository(db)

    workspaces = ws_repo.list_all()
    assert len(workspaces) == 1
    assert workspaces[0].is_personal is True

    ts = utc_now_iso()
    ws = ws_repo.create(
        Workspace(id=new_id(), name="Freelance", slug="freelance", created_at=ts, updated_at=ts)
    )
    with pytest.raises(ConflictError):
        ws_repo.create(
            Workspace(id=new_id(), name="Dup", slug="freelance", created_at=ts, updated_at=ts)
        )

    client = client_repo.create(
        Client(id=new_id(), workspace_id=ws.id, name="Acme", created_at=ts, updated_at=ts)
    )
    proj = proj_repo.create(
        Project(
            id=new_id(),
            workspace_id=ws.id,
            client_id=client.id,
            name="Invoice Automation",
            created_at=ts,
            updated_at=ts,
        )
    )
    assert len(proj_repo.list_by_workspace(ws.id, client_id=client.id)) == 1

    # Cross-workspace client rejected
    personal_ws = workspaces[0]
    with pytest.raises(ValidationError):
        proj_repo.create(
            Project(
                id=new_id(),
                workspace_id=personal_ws.id,
                client_id=client.id,
                name="Cross",
                created_at=ts,
                updated_at=ts,
            )
        )

    # Deleting workspace cascades to client and project
    assert ws_repo.delete(ws.id) is True
    assert client_repo.get(client.id) is None
    assert proj_repo.get(proj.id) is None


def test_model_and_integration_repos(tmp_path: Path) -> None:
    db = _setup_db(tmp_path)
    ws = SQLiteWorkspaceRepository(db).list_all()[0]
    model_repo = SQLiteModelConfigRepository(db)
    integ_repo = SQLiteIntegrationConfigRepository(db)

    default_model = model_repo.get_default()
    assert default_model is not None
    assert default_model.model_identifier == "qwen3:4b"

    ts = utc_now_iso()
    second = model_repo.create(
        ModelConfiguration(
            id=new_id(),
            name="External Qwen",
            provider_type=ProviderType.OLLAMA,
            runtime_mode=RuntimeMode.EXTERNAL,
            endpoint="http://localhost:11434",
            model_identifier="qwen3:8b",
            context_window=8192,
            is_default=True,
            created_at=ts,
            updated_at=ts,
        )
    )
    assert model_repo.get_default() == second
    old_default = model_repo.get(default_model.id)
    assert old_default is not None and old_default.is_default is False

    integ = integ_repo.create(
        IntegrationConfiguration(
            id=new_id(),
            workspace_id=ws.id,
            name="MOM Webhook",
            integration_type=IntegrationType.WEBHOOK,
            config={"url": "https://example.invalid/hook"},
            secret_ref="SAGE_MOM_SECRET",
            created_at=ts,
            updated_at=ts,
        )
    )
    assert len(integ_repo.list_by_workspace(ws.id)) == 1
    assert integ_repo.delete(integ.id) is True
