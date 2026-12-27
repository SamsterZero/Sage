"""Schema validation tests for 001_initial.sql."""

from __future__ import annotations

import sqlite3
import unittest
from pathlib import Path

MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "sage"
    / "storage"
    / "sqlite"
    / "migrations"
    / "001_initial.sql"
)


def create_migrated_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON;")
    sql = MIGRATION_PATH.read_text(encoding="utf-8")
    conn.executescript(sql)
    # executescript resets nothing on :memory:, but ensure FK is on
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def seed_workspace_and_project(
    conn: sqlite3.Connection,
    workspace_id: str = "ws-1",
    client_id: str | None = None,
    project_id: str = "proj-1",
) -> None:
    ts = "2026-12-27T00:00:00Z"
    conn.execute(
        "INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (workspace_id, "Personal", f"slug-{workspace_id}", 1, ts, ts),
    )
    if client_id is not None:
        conn.execute(
            "INSERT INTO clients (id, workspace_id, name, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (client_id, workspace_id, "Client A", None, ts, ts),
        )
    conn.execute(
        "INSERT INTO projects "
        "(id, workspace_id, client_id, name, description, status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (project_id, workspace_id, client_id, "Project 1", None, "active", ts, ts),
    )


def seed_execution_and_artifact(
    conn: sqlite3.Connection,
    project_id: str = "proj-1",
    run_id: str = "run-1",
    execution_id: str = "exec-1",
    artifact_id: str = "art-1",
    version: int = 1,
) -> None:
    ts = "2026-12-27T00:00:00Z"
    conn.execute(
        "INSERT INTO analysis_runs "
        "(id, project_id, status, current_stage, auto_advance, created_at, updated_at) "
        "VALUES (?, ?, 'running', 'problem_analysis', 0, ?, ?)",
        (run_id, project_id, ts, ts),
    )
    conn.execute(
        "INSERT INTO agent_executions "
        "(id, run_id, agent_name, stage, attempt, status, model_snapshot_json, started_at) "
        "VALUES (?, ?, 'problem_analyst', 'problem_analysis', 1, 'succeeded', '{}', ?)",
        (execution_id, run_id, ts),
    )
    conn.execute(
        "INSERT INTO agent_artifacts "
        "(id, execution_id, artifact_type, version, parent_artifact_id, "
        "created_by, schema_version, content_json, status, created_at) "
        "VALUES (?, ?, 'problem_brief', ?, NULL, 'agent', '1.0', '{}', 'pending_approval', ?)",
        (artifact_id, execution_id, version, ts),
    )


class TestInitialMigration(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = create_migrated_db()

    def tearDown(self) -> None:
        self.conn.close()

    def test_foreign_key_integrity_check(self) -> None:
        seed_workspace_and_project(self.conn, client_id="client-1")
        violations = self.conn.execute("PRAGMA foreign_key_check;").fetchall()
        self.assertEqual(violations, [])

    def test_text_primary_keys_reject_null_and_omitted_ids(self) -> None:
        ts = "2026-12-27T00:00:00Z"
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO workspaces (name, slug, is_personal, created_at, updated_at) "
                "VALUES ('Omitted', 'omitted', 0, ?, ?)",
                (ts, ts),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at) "
                "VALUES (NULL, 'NullID', 'null-id', 0, ?, ?)",
                (ts, ts),
            )

    def test_cross_workspace_client_rejected(self) -> None:
        ts = "2026-12-27T00:00:00Z"
        seed_workspace_and_project(
            self.conn, workspace_id="ws-1", client_id="client-1", project_id="proj-1"
        )
        self.conn.execute(
            "INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at) "
            "VALUES ('ws-2', 'Other', 'other', 0, ?, ?)",
            (ts, ts),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO projects "
                "(id, workspace_id, client_id, name, status, created_at, updated_at) "
                "VALUES ('proj-bad', 'ws-2', 'client-1', 'Bad', 'active', ?, ?)",
                (ts, ts),
            )

    def test_check_constraints(self) -> None:
        ts = "2026-12-27T00:00:00Z"
        seed_workspace_and_project(self.conn)

        # Invalid boolean
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at) "
                "VALUES ('ws-bad', 'Bad', 'bad', 2, ?, ?)",
                (ts, ts),
            )

        # Invalid source_type
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO sources "
                "(id, project_id, name, source_type, content_hash, processing_status, imported_at) "
                "VALUES ('src-bad', 'proj-1', 'bad.zip', 'zip', 'abc', 'pending', ?)",
                (ts,),
            )

        # Invalid processing_status
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO sources "
                "(id, project_id, name, source_type, content_hash, processing_status, imported_at) "
                "VALUES ('src-bad2', 'proj-1', 'a.md', 'markdown', 'abc', 'unknown', ?)",
                (ts,),
            )

        # Invalid provider_type
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO model_configurations "
                "(id, name, provider_type, runtime_mode, endpoint, "
                "model_identifier, context_window, is_default, created_at, updated_at) "
                "VALUES ('mc-1', 'bad', 'bedrock', 'external', 'http://localhost', "
                "'m', 4096, 0, ?, ?)",
                (ts, ts),
            )

        # Invalid runtime_mode
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO model_configurations "
                "(id, name, provider_type, runtime_mode, endpoint, "
                "model_identifier, context_window, is_default, created_at, updated_at) "
                "VALUES ('mc-2', 'bad2', 'ollama', 'cloud', 'http://localhost', "
                "'m', 4096, 0, ?, ?)",
                (ts, ts),
            )

    def test_source_deduplication_and_fts5_sync(self) -> None:
        ts = "2026-12-27T00:00:00Z"
        seed_workspace_and_project(self.conn)
        self.conn.execute(
            "INSERT INTO sources "
            "(id, project_id, name, source_type, content_hash, processing_status, imported_at) "
            "VALUES ('src-1', 'proj-1', 'notes.md', 'markdown', 'hash-123', 'processed', ?)",
            (ts,),
        )
        # Duplicate content_hash in same project rejected
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO sources "
                "(id, project_id, name, source_type, content_hash, processing_status, imported_at) "
                "VALUES ('src-2', 'proj-1', 'dup.md', 'markdown', 'hash-123', 'processed', ?)",
                (ts,),
            )

        # Insert chunk -> FTS5 indexed
        self.conn.execute(
            "INSERT INTO source_chunks (source_id, chunk_index, content, token_estimate) "
            "VALUES ('src-1', 0, 'automate invoice reconciliation workflow', 5)"
        )
        rows = self.conn.execute(
            "SELECT sc.id, s.project_id FROM source_chunks_fts f "
            "JOIN source_chunks sc ON sc.id = f.rowid "
            "JOIN sources s ON s.id = sc.source_id "
            "WHERE source_chunks_fts MATCH 'reconciliation'"
        ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], "proj-1")

        # Update chunk -> FTS5 updated
        chunk_id = rows[0][0]
        self.conn.execute(
            "UPDATE source_chunks SET content = 'manual spreadsheet billing process' WHERE id = ?",
            (chunk_id,),
        )
        old_rows = self.conn.execute(
            "SELECT rowid FROM source_chunks_fts WHERE source_chunks_fts MATCH 'reconciliation'"
        ).fetchall()
        new_rows = self.conn.execute(
            "SELECT rowid FROM source_chunks_fts WHERE source_chunks_fts MATCH 'spreadsheet'"
        ).fetchall()
        self.assertEqual(old_rows, [])
        self.assertEqual(len(new_rows), 1)

        # Delete source -> cascades to source_chunks -> FTS5 delete trigger fires
        self.conn.execute("DELETE FROM sources WHERE id = 'src-1'")
        after_delete = self.conn.execute(
            "SELECT rowid FROM source_chunks_fts WHERE source_chunks_fts MATCH 'spreadsheet'"
        ).fetchall()
        self.assertEqual(after_delete, [])

    def test_artifact_version_uniqueness_and_user_revision(self) -> None:
        ts = "2026-12-27T00:00:00Z"
        seed_workspace_and_project(self.conn)
        seed_execution_and_artifact(self.conn)

        # Duplicate (execution_id, artifact_type, version) rejected
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO agent_artifacts "
                "(id, execution_id, artifact_type, version, parent_artifact_id, "
                "created_by, schema_version, content_json, status, created_at) "
                "VALUES ('art-dup', 'exec-1', 'problem_brief', 1, NULL, "
                "'user', '1.0', '{}', 'draft', ?)",
                (ts,),
            )

        # User revision with version = 2 and parent_artifact_id = 'art-1' succeeds
        self.conn.execute(
            "INSERT INTO agent_artifacts "
            "(id, execution_id, artifact_type, version, parent_artifact_id, "
            "created_by, schema_version, content_json, status, created_at) "
            "VALUES ('art-2', 'exec-1', 'problem_brief', 2, 'art-1', "
            "'user', '1.0', '{}', 'pending_approval', ?)",
            (ts,),
        )

        # Deleting art-1 alone while art-2 references it is rejected (NO ACTION at statement end)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM agent_artifacts WHERE id = 'art-1'")

        # Deleting the owning execution cascades and removes the complete artifact lineage
        self.conn.execute("DELETE FROM agent_executions WHERE id = 'exec-1'")
        remaining = self.conn.execute("SELECT COUNT(*) FROM agent_artifacts").fetchone()[0]
        self.assertEqual(remaining, 0)

    def test_approval_lifecycle_single_pending_invariant(self) -> None:
        ts = "2026-12-27T00:00:00Z"
        seed_workspace_and_project(self.conn)
        seed_execution_and_artifact(self.conn)

        self.conn.execute(
            "INSERT INTO approvals (id, artifact_id, status, created_at) "
            "VALUES ('app-1', 'art-1', 'pending', ?)",
            (ts,),
        )
        # Second pending approval on same artifact rejected
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO approvals (id, artifact_id, status, created_at) "
                "VALUES ('app-2', 'art-1', 'pending', ?)",
                (ts,),
            )

        # Supersede first pending approval, then a new pending approval can be created
        self.conn.execute(
            "UPDATE approvals SET status = 'superseded', decided_at = ? WHERE id = 'app-1'",
            (ts,),
        )
        self.conn.execute(
            "INSERT INTO approvals (id, artifact_id, status, created_at) "
            "VALUES ('app-2', 'art-1', 'pending', ?)",
            (ts,),
        )
        count = self.conn.execute(
            "SELECT COUNT(*) FROM approvals WHERE artifact_id = 'art-1'"
        ).fetchone()[0]
        self.assertEqual(count, 2)


if __name__ == "__main__":
    unittest.main()
