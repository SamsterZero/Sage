"""Unit tests for PostgreSQL compact schema, storage factory, and repository serialization."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from sage.core.config import Settings
from sage.core.security import sha256_text
from sage.domain.entities import Source, SourceChunk, Workspace
from sage.domain.enums import ProcessingStatus, SourceType
from sage.storage.postgres.repos import PostgresSourceRepository, PostgresWorkspaceRepository
from sage.storage.postgres.workflow_repos import PostgresAnalysisRunRepository

ROOT = Path(__file__).resolve().parents[2]


def test_postgres_migration_uses_compact_column_types() -> None:
    sql = (
        ROOT / "src" / "sage" / "storage" / "postgres" / "migrations" / "001_initial.sql"
    ).read_text(encoding="utf-8")
    for expected in (
        "UUID PRIMARY KEY",
        "BYTEA NOT NULL CHECK (octet_length(content_hash) = 32)",
        "BOOLEAN NOT NULL",
        "TIMESTAMPTZ NOT NULL",
        "CREATE TYPE project_status AS ENUM",
        "CREATE TYPE run_status AS ENUM",
        "SMALLINT NOT NULL",
        "JSONB NOT NULL",
        "TSVECTOR GENERATED ALWAYS AS",
        "USING GIN(content_tsv)",
    ):
        assert expected in sql


def test_settings_default_database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SAGE_DATABASE_URL", raising=False)
    cfg = Settings(data_dir=tmp_path, _env_file=None)  # type: ignore[call-arg]
    assert cfg.database_url.startswith("postgresql://")


def test_postgres_row_conversions_for_uuid_bytea_and_timestamps() -> None:
    ws_id = uuid.uuid4()
    now = datetime(2026, 12, 28, 3, 30, tzinfo=UTC)
    ws = PostgresWorkspaceRepository._row_to_entity(  # type: ignore[reportPrivateUsage]
        {
            "id": ws_id,
            "name": "Personal",
            "slug": "personal",
            "is_personal": True,
            "created_at": now,
            "updated_at": now,
        }
    )
    assert isinstance(ws, Workspace)
    assert ws.id == str(ws_id)
    assert ws.is_personal is True
    assert ws.created_at == now.isoformat()

    digest_hex = sha256_text("hello postgres")
    src_id = uuid.uuid4()
    proj_id = uuid.uuid4()
    src = PostgresSourceRepository._row_to_source(  # type: ignore[reportPrivateUsage]
        {
            "id": src_id,
            "project_id": proj_id,
            "name": "notes.md",
            "source_type": "markdown",
            "file_path": None,
            "content_hash": memoryview(bytes.fromhex(digest_hex)),
            "processing_status": "processed",
            "metadata_json": {"chars": 14},
            "imported_at": now,
        }
    )
    assert isinstance(src, Source)
    assert src.source_type == SourceType.MARKDOWN
    assert src.processing_status == ProcessingStatus.PROCESSED
    assert src.content_hash == digest_hex
    assert src.metadata == {"chars": 14}

    chunk = PostgresSourceRepository._row_to_chunk(  # type: ignore[reportPrivateUsage]
        {
            "id": 42,
            "source_id": src_id,
            "chunk_index": 0,
            "content": "hello postgres",
            "location_json": {"line": 1},
            "token_estimate": 3,
        }
    )
    assert isinstance(chunk, SourceChunk)
    assert chunk.id == 42


def test_postgres_claim_next_queued_uses_skip_locked() -> None:
    class _FakeCur:
        def __init__(self, row: dict[str, Any] | None) -> None:
            self._row = row

        def fetchone(self) -> dict[str, Any] | None:
            return self._row

    class _FakeConn:
        def __init__(self) -> None:
            self.queries: list[str] = []

        def execute(self, sql: str, params: tuple[Any, ...] = ()) -> _FakeCur:
            self.queries.append(sql)
            return _FakeCur(None)

    class _FakeTx:
        def __init__(self, conn: _FakeConn) -> None:
            self._conn = conn

        def __enter__(self) -> _FakeConn:
            return self._conn

        def __exit__(self, *args: object) -> None:
            return None

    class _FakeDb:
        def __init__(self) -> None:
            self.conn = _FakeConn()

        def transaction(self) -> _FakeTx:
            return _FakeTx(self.conn)

    fake_db = _FakeDb()
    repo = PostgresAnalysisRunRepository(fake_db)  # type: ignore[arg-type]
    assert repo.claim_next_queued() is None
    assert any("FOR UPDATE SKIP LOCKED" in q for q in fake_db.conn.queries)
