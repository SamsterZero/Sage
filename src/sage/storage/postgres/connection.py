"""PostgreSQL connection pooling and SQL migration runner."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from sage.core.config import Settings
from sage.core.security import new_id, utc_now_iso

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


class PostgresDatabaseManager:
    """Manages psycopg connection pooling and ordered PostgreSQL migrations."""

    def __init__(self, dsn: str, min_size: int = 1, max_size: int = 10) -> None:
        self.dsn = dsn
        self._pool: ConnectionPool[psycopg.Connection[dict[str, Any]]] = ConnectionPool(
            conninfo=dsn,
            min_size=min_size,
            max_size=max_size,
            kwargs={"row_factory": dict_row},
            open=True,
        )

    @contextmanager
    def connection(self) -> Generator[psycopg.Connection[dict[str, Any]], None, None]:
        with self._pool.connection() as conn:
            yield conn

    @contextmanager
    def transaction(self) -> Generator[psycopg.Connection[dict[str, Any]], None, None]:
        with self._pool.connection() as conn, conn.transaction():
            yield conn

    def migrate(self) -> list[str]:
        """Apply any pending SQL migrations in lexical order."""
        applied: list[str] = []
        with self.transaction() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (0x53414745,))
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version    TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
            existing = {str(row["version"]) for row in rows}
            for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
                version = sql_file.stem
                if version in existing:
                    continue
                conn.execute(sql_file.read_bytes())
                conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (version,),
                )
                applied.append(version)
        return applied

    def seed_defaults(self, settings: Settings) -> None:
        """Ensure a personal workspace and default CPU-friendly model exist."""
        ts = utc_now_iso()
        with self.transaction() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (0x53414746,))
            personal = conn.execute(
                "SELECT id FROM workspaces WHERE is_personal = TRUE LIMIT 1"
            ).fetchone()
            if personal is None:
                conn.execute(
                    """
                    INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at)
                    VALUES (%s, 'Personal', 'personal', TRUE, %s, %s)
                    """,
                    (new_id(), ts, ts),
                )

            default_model = conn.execute(
                """
                SELECT id, name, provider_type, endpoint
                FROM model_configurations
                WHERE is_default = TRUE
                LIMIT 1
                """
            ).fetchone()
            if default_model is None:
                any_model = conn.execute("SELECT id FROM model_configurations LIMIT 1").fetchone()
                if any_model is None:
                    conn.execute(
                        """
                        INSERT INTO model_configurations (
                            id, name, provider_type, runtime_mode, endpoint, model_identifier,
                            context_window, generation_params_json, is_default,
                            created_at, updated_at
                        )
                        VALUES (
                            %s, 'Default Local Ollama', 'ollama', 'external',
                            %s, %s, %s, %s, TRUE, %s, %s
                        )
                        """,
                        (
                            new_id(),
                            settings.ollama_endpoint,
                            settings.default_model,
                            settings.default_context_window,
                            Jsonb({"temperature": 0.2, "num_ctx": settings.default_context_window}),
                            ts,
                            ts,
                        ),
                    )
            elif (
                str(default_model["name"]) == "Default Local Ollama"
                and str(default_model["provider_type"]) == "ollama"
                and str(default_model["endpoint"])
                in {
                    "http://localhost:11434",
                    "http://127.0.0.1:11434",
                    "http://ollama:11434",
                    "http://host.containers.internal:11434",
                    "http://host.docker.internal:11434",
                }
                and str(default_model["endpoint"]) != settings.ollama_endpoint
            ):
                conn.execute(
                    """
                    UPDATE model_configurations
                    SET endpoint = %s, updated_at = %s
                    WHERE id = %s
                    """,
                    (settings.ollama_endpoint, ts, str(default_model["id"])),
                )

    def health_check(self) -> bool:
        """Verify PostgreSQL connectivity."""
        try:
            with self.connection() as conn:
                row = conn.execute("SELECT 1 AS ok").fetchone()
            return row is not None and row.get("ok") == 1
        except Exception:
            return False

    def close(self) -> None:
        """Close all pooled PostgreSQL connections."""
        self._pool.close()
