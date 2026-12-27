"""SQLite connection management, migrations, and initial default seeding."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from sage.core.config import Settings
from sage.core.security import new_id, utc_now_iso

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


class DatabaseManager:
    """Manages SQLite connections, PRAGMA enforcement, and schema migrations."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    @property
    def db_path(self) -> Path:
        return self._db_path

    def connect(self) -> sqlite3.Connection:
        """Open a SQLite connection with foreign-key and WAL enforcement."""
        if str(self._db_path) != ":memory:":
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    @contextmanager
    def session(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager that commits on success and rolls back on exception."""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def migrate(self, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
        """Apply all pending SQL migrations in lexical order."""
        applied_now: list[str] = []
        with self.session() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version    TEXT PRIMARY KEY NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
            existing = {
                row["version"]
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for sql_file in sorted(migrations_dir.glob("*.sql")):
                version = sql_file.stem
                if version in existing:
                    continue
                script = sql_file.read_text(encoding="utf-8")
                conn.executescript(script)
                conn.execute("PRAGMA foreign_keys = ON;")
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                    (version, utc_now_iso()),
                )
                applied_now.append(version)
        return applied_now

    def seed_defaults(self, settings: Settings) -> None:
        """Ensure a personal workspace and default CPU-friendly model exist."""
        ts = utc_now_iso()
        with self.session() as conn:
            personal = conn.execute(
                "SELECT id FROM workspaces WHERE is_personal = 1 LIMIT 1"
            ).fetchone()
            if personal is None:
                conn.execute(
                    """
                    INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at)
                    VALUES (?, 'Personal', 'personal', 1, ?, ?)
                    """,
                    (new_id(), ts, ts),
                )

            default_model = conn.execute(
                "SELECT id FROM model_configurations WHERE is_default = 1 LIMIT 1"
            ).fetchone()
            if default_model is None:
                any_model = conn.execute("SELECT id FROM model_configurations LIMIT 1").fetchone()
                if any_model is None:
                    gen_params = json.dumps(
                        {"temperature": 0.2, "num_ctx": settings.default_context_window}
                    )
                    conn.execute(
                        """
                        INSERT INTO model_configurations (
                            id, name, provider_type, runtime_mode, endpoint,
                            model_identifier, context_window, generation_params_json,
                            is_default, created_at, updated_at
                        )
                        VALUES (?, ?, 'ollama', 'external', ?, ?, ?, ?, 1, ?, ?)
                        """,
                        (
                            new_id(),
                            f"Default ({settings.default_model})",
                            settings.ollama_endpoint,
                            settings.default_model,
                            settings.default_context_window,
                            gen_params,
                            ts,
                            ts,
                        ),
                    )
