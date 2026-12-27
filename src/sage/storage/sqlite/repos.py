"""SQLite implementations of SAGE repositories."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, cast

from sage.core.exceptions import ConflictError, NotFoundError, ValidationError
from sage.domain.entities import (
    AgentModelAssignment,
    Client,
    IntegrationConfiguration,
    ModelConfiguration,
    Project,
    ProviderCapabilities,
    Source,
    SourceChunk,
    SourceSearchHit,
    Workspace,
)
from sage.domain.enums import (
    AgentName,
    IntegrationType,
    ProcessingStatus,
    ProjectStatus,
    ProviderType,
    RuntimeMode,
    SourceType,
)
from sage.storage.sqlite.connection import DatabaseManager

_FTS_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def _build_fts_query(raw_query: str) -> str | None:
    tokens = _FTS_TOKEN_RE.findall(raw_query)
    if not tokens:
        return None
    return " ".join(f'"{tok}"' for tok in tokens)


def translate_integrity_error(exc: sqlite3.IntegrityError, context: str) -> Exception:
    msg = str(exc)
    if "UNIQUE" in msg:
        return ConflictError(f"{context} already exists or violates uniqueness constraint")
    if "FOREIGN KEY" in msg or "CHECK" in msg or "NOT NULL" in msg:
        return ValidationError(f"{context} violates integrity constraint: {msg}")
    return ConflictError(f"{context}: {msg}")


class SQLiteWorkspaceRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> Workspace:
        return Workspace(
            id=row["id"],
            name=row["name"],
            slug=row["slug"],
            is_personal=bool(row["is_personal"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, workspace: Workspace) -> Workspace:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        workspace.id,
                        workspace.name,
                        workspace.slug,
                        int(workspace.is_personal),
                        workspace.created_at,
                        workspace.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Workspace") from exc
        return workspace

    def get(self, workspace_id: str) -> Workspace | None:
        with self._db.session() as conn:
            row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
            return self._row_to_entity(row) if row else None

    def get_by_slug(self, slug: str) -> Workspace | None:
        with self._db.session() as conn:
            row = conn.execute("SELECT * FROM workspaces WHERE slug = ?", (slug,)).fetchone()
            return self._row_to_entity(row) if row else None

    def list_all(self) -> list[Workspace]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM workspaces ORDER BY is_personal DESC, created_at ASC"
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def update(self, workspace: Workspace) -> Workspace:
        try:
            with self._db.session() as conn:
                cur = conn.execute(
                    """
                    UPDATE workspaces
                    SET name = ?, slug = ?, is_personal = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        workspace.name,
                        workspace.slug,
                        int(workspace.is_personal),
                        workspace.updated_at,
                        workspace.id,
                    ),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"Workspace not found: {workspace.id}")
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Workspace") from exc
        return workspace

    def delete(self, workspace_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
            return cur.rowcount > 0


class SQLiteClientRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> Client:
        return Client(
            id=row["id"],
            workspace_id=row["workspace_id"],
            name=row["name"],
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, client: Client) -> Client:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO clients (id, workspace_id, name, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        client.id,
                        client.workspace_id,
                        client.name,
                        client.notes,
                        client.created_at,
                        client.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Client") from exc
        return client

    def get(self, client_id: str) -> Client | None:
        with self._db.session() as conn:
            row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
            return self._row_to_entity(row) if row else None

    def list_by_workspace(self, workspace_id: str) -> list[Client]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM clients WHERE workspace_id = ? ORDER BY created_at ASC",
                (workspace_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def update(self, client: Client) -> Client:
        try:
            with self._db.session() as conn:
                cur = conn.execute(
                    """
                    UPDATE clients SET name = ?, notes = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (client.name, client.notes, client.updated_at, client.id),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"Client not found: {client.id}")
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Client") from exc
        return client

    def delete(self, client_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))
            return cur.rowcount > 0


class SQLiteProjectRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> Project:
        return Project(
            id=row["id"],
            workspace_id=row["workspace_id"],
            client_id=row["client_id"],
            name=row["name"],
            description=row["description"],
            status=ProjectStatus(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, project: Project) -> Project:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO projects (
                        id, workspace_id, client_id, name,
                        description, status, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        project.id,
                        project.workspace_id,
                        project.client_id,
                        project.name,
                        project.description,
                        project.status.value,
                        project.created_at,
                        project.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Project") from exc
        return project

    def get(self, project_id: str) -> Project | None:
        with self._db.session() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return self._row_to_entity(row) if row else None

    def list_by_workspace(self, workspace_id: str, client_id: str | None = None) -> list[Project]:
        with self._db.session() as conn:
            if client_id is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM projects
                    WHERE workspace_id = ? AND client_id = ?
                    ORDER BY created_at DESC
                    """,
                    (workspace_id, client_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM projects
                    WHERE workspace_id = ?
                    ORDER BY created_at DESC
                    """,
                    (workspace_id,),
                ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def update(self, project: Project) -> Project:
        try:
            with self._db.session() as conn:
                cur = conn.execute(
                    """
                    UPDATE projects
                    SET client_id = ?, name = ?, description = ?, status = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        project.client_id,
                        project.name,
                        project.description,
                        project.status.value,
                        project.updated_at,
                        project.id,
                    ),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"Project not found: {project.id}")
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Project") from exc
        return project

    def delete(self, project_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            return cur.rowcount > 0


class SQLiteModelConfigRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> ModelConfiguration:
        caps_raw: dict[str, Any] = (
            cast(dict[str, Any], json.loads(row["capabilities_json"]))
            if row["capabilities_json"]
            else {}
        )
        secret_ref = row["secret_ref"]
        return ModelConfiguration(
            id=row["id"],
            name=row["name"],
            provider_type=ProviderType(row["provider_type"]),
            runtime_mode=RuntimeMode(row["runtime_mode"]),
            endpoint=row["endpoint"],
            model_identifier=row["model_identifier"],
            context_window=row["context_window"],
            generation_params=json.loads(row["generation_params_json"]),
            secret_ref=secret_ref,
            has_api_key=bool(secret_ref),
            capabilities=ProviderCapabilities.model_validate(caps_raw),
            provider_config=(
                json.loads(row["provider_config_json"]) if row["provider_config_json"] else {}
            ),
            is_default=bool(row["is_default"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, config: ModelConfiguration) -> ModelConfiguration:
        try:
            with self._db.session() as conn:
                if config.is_default:
                    conn.execute(
                        "UPDATE model_configurations SET is_default = 0 WHERE is_default = 1"
                    )
                conn.execute(
                    """
                    INSERT INTO model_configurations (
                        id, name, provider_type, runtime_mode, endpoint,
                        model_identifier, context_window, generation_params_json,
                        secret_ref, capabilities_json, provider_config_json,
                        is_default, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        config.id,
                        config.name,
                        config.provider_type.value,
                        config.runtime_mode.value,
                        config.endpoint,
                        config.model_identifier,
                        config.context_window,
                        json.dumps(config.generation_params),
                        config.secret_ref,
                        json.dumps(config.capabilities.model_dump(mode="json")),
                        json.dumps(config.provider_config),
                        int(config.is_default),
                        config.created_at,
                        config.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "ModelConfiguration") from exc
        return config

    def get(self, config_id: str) -> ModelConfiguration | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM model_configurations WHERE id = ?", (config_id,)
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def get_default(self) -> ModelConfiguration | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM model_configurations WHERE is_default = 1 LIMIT 1"
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def list_all(self) -> list[ModelConfiguration]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM model_configurations ORDER BY is_default DESC, name ASC"
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def update(self, config: ModelConfiguration) -> ModelConfiguration:
        try:
            with self._db.session() as conn:
                if config.is_default:
                    conn.execute(
                        "UPDATE model_configurations SET is_default = 0 "
                        "WHERE is_default = 1 AND id != ?",
                        (config.id,),
                    )
                cur = conn.execute(
                    """
                    UPDATE model_configurations
                    SET name = ?, provider_type = ?, runtime_mode = ?, endpoint = ?,
                        model_identifier = ?, context_window = ?, generation_params_json = ?,
                        secret_ref = ?, capabilities_json = ?, provider_config_json = ?,
                        is_default = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        config.name,
                        config.provider_type.value,
                        config.runtime_mode.value,
                        config.endpoint,
                        config.model_identifier,
                        config.context_window,
                        json.dumps(config.generation_params),
                        config.secret_ref,
                        json.dumps(config.capabilities.model_dump(mode="json")),
                        json.dumps(config.provider_config),
                        int(config.is_default),
                        config.updated_at,
                        config.id,
                    ),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"ModelConfiguration not found: {config.id}")
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "ModelConfiguration") from exc
        return config

    def patch(self, config_id: str, updates: dict[str, Any]) -> ModelConfiguration:
        try:
            with self._db.session() as conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT * FROM model_configurations WHERE id = ?", (config_id,)
                ).fetchone()
                if row is None:
                    raise NotFoundError(f"ModelConfiguration not found: {config_id}")
                existing = self._row_to_entity(row)
                merged = existing.model_copy(update=updates)
                if merged.is_default:
                    conn.execute(
                        "UPDATE model_configurations SET is_default = 0 "
                        "WHERE is_default = 1 AND id != ?",
                        (merged.id,),
                    )
                conn.execute(
                    """
                    UPDATE model_configurations
                    SET name = ?, provider_type = ?, runtime_mode = ?, endpoint = ?,
                        model_identifier = ?, context_window = ?, generation_params_json = ?,
                        secret_ref = ?, capabilities_json = ?, provider_config_json = ?,
                        is_default = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        merged.name,
                        merged.provider_type.value,
                        merged.runtime_mode.value,
                        merged.endpoint,
                        merged.model_identifier,
                        merged.context_window,
                        json.dumps(merged.generation_params),
                        merged.secret_ref,
                        json.dumps(merged.capabilities.model_dump(mode="json")),
                        json.dumps(merged.provider_config),
                        int(merged.is_default),
                        merged.updated_at,
                        merged.id,
                    ),
                )
                return merged
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "ModelConfiguration") from exc

    def delete(self, config_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM model_configurations WHERE id = ?", (config_id,))
            return cur.rowcount > 0


class SQLiteAgentModelAssignmentRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> AgentModelAssignment:
        return AgentModelAssignment(
            agent_name=AgentName(row["agent_name"]),
            model_config_id=row["model_config_id"],
            updated_at=row["updated_at"],
        )

    def list_all(self) -> list[AgentModelAssignment]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_model_assignments ORDER BY agent_name ASC"
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def get(self, agent_name: AgentName) -> AgentModelAssignment | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM agent_model_assignments WHERE agent_name = ?",
                (agent_name.value,),
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def upsert(self, assignment: AgentModelAssignment) -> AgentModelAssignment:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO agent_model_assignments (agent_name, model_config_id, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(agent_name) DO UPDATE SET
                        model_config_id = excluded.model_config_id,
                        updated_at = excluded.updated_at
                    """,
                    (
                        assignment.agent_name.value,
                        assignment.model_config_id,
                        assignment.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "AgentModelAssignment") from exc
        return assignment

    def delete(self, agent_name: AgentName) -> bool:
        with self._db.session() as conn:
            cur = conn.execute(
                "DELETE FROM agent_model_assignments WHERE agent_name = ?",
                (agent_name.value,),
            )
            return cur.rowcount > 0


class SQLiteIntegrationConfigRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> IntegrationConfiguration:
        return IntegrationConfiguration(
            id=row["id"],
            workspace_id=row["workspace_id"],
            name=row["name"],
            integration_type=IntegrationType(row["integration_type"]),
            config=json.loads(row["config_json"]),
            secret_ref=row["secret_ref"],
            is_enabled=bool(row["is_enabled"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, config: IntegrationConfiguration) -> IntegrationConfiguration:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO integration_configurations (
                        id, workspace_id, name, integration_type, config_json,
                        secret_ref, is_enabled, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        config.id,
                        config.workspace_id,
                        config.name,
                        config.integration_type.value,
                        json.dumps(config.config),
                        config.secret_ref,
                        int(config.is_enabled),
                        config.created_at,
                        config.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "IntegrationConfiguration") from exc
        return config

    def get(self, config_id: str) -> IntegrationConfiguration | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM integration_configurations WHERE id = ?", (config_id,)
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def list_by_workspace(self, workspace_id: str) -> list[IntegrationConfiguration]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM integration_configurations WHERE workspace_id = ? ORDER BY name ASC",
                (workspace_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def update(self, config: IntegrationConfiguration) -> IntegrationConfiguration:
        try:
            with self._db.session() as conn:
                cur = conn.execute(
                    """
                    UPDATE integration_configurations
                    SET name = ?, integration_type = ?, config_json = ?,
                        secret_ref = ?, is_enabled = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        config.name,
                        config.integration_type.value,
                        json.dumps(config.config),
                        config.secret_ref,
                        int(config.is_enabled),
                        config.updated_at,
                        config.id,
                    ),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"IntegrationConfiguration not found: {config.id}")
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "IntegrationConfiguration") from exc
        return config

    def delete(self, config_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM integration_configurations WHERE id = ?", (config_id,))
            return cur.rowcount > 0


class SQLiteSourceRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_source(row: sqlite3.Row) -> Source:
        return Source(
            id=row["id"],
            project_id=row["project_id"],
            name=row["name"],
            source_type=SourceType(row["source_type"]),
            file_path=row["file_path"],
            content_hash=row["content_hash"],
            processing_status=ProcessingStatus(row["processing_status"]),
            metadata=json.loads(row["metadata_json"]),
            imported_at=row["imported_at"],
        )

    @staticmethod
    def _row_to_chunk(row: sqlite3.Row) -> SourceChunk:
        return SourceChunk(
            id=row["id"],
            source_id=row["source_id"],
            chunk_index=row["chunk_index"],
            content=row["content"],
            location=json.loads(row["location_json"]),
            token_estimate=row["token_estimate"],
        )

    def create_with_chunks(
        self, source: Source, chunks: list[SourceChunk]
    ) -> tuple[Source, list[SourceChunk]]:
        saved_chunks: list[SourceChunk] = []
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO sources (
                        id, project_id, name, source_type, file_path,
                        content_hash, processing_status, metadata_json, imported_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        source.id,
                        source.project_id,
                        source.name,
                        source.source_type.value,
                        source.file_path,
                        source.content_hash,
                        source.processing_status.value,
                        json.dumps(source.metadata),
                        source.imported_at,
                    ),
                )
                for chunk in chunks:
                    cur = conn.execute(
                        """
                        INSERT INTO source_chunks (
                            source_id, chunk_index, content, location_json, token_estimate
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            source.id,
                            chunk.chunk_index,
                            chunk.content,
                            json.dumps(chunk.location),
                            chunk.token_estimate,
                        ),
                    )
                    saved_chunks.append(
                        chunk.model_copy(update={"id": cur.lastrowid, "source_id": source.id})
                    )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Source") from exc
        return source, saved_chunks

    def get(self, source_id: str) -> Source | None:
        with self._db.session() as conn:
            row = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
            return self._row_to_source(row) if row else None

    def get_by_hash(self, project_id: str, content_hash: str) -> Source | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM sources WHERE project_id = ? AND content_hash = ?",
                (project_id, content_hash),
            ).fetchone()
            return self._row_to_source(row) if row else None

    def list_by_project(self, project_id: str) -> list[Source]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM sources WHERE project_id = ? ORDER BY imported_at DESC",
                (project_id,),
            ).fetchall()
            return [self._row_to_source(r) for r in rows]

    def list_chunks(self, source_id: str) -> list[SourceChunk]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM source_chunks WHERE source_id = ? ORDER BY chunk_index ASC",
                (source_id,),
            ).fetchall()
            return [self._row_to_chunk(r) for r in rows]

    def search_chunks(self, project_id: str, query: str, limit: int = 20) -> list[SourceSearchHit]:
        fts_query = _build_fts_query(query)
        if fts_query is None:
            return []
        with self._db.session() as conn:
            rows = conn.execute(
                """
                SELECT sc.id, sc.source_id, sc.chunk_index, sc.content,
                       sc.location_json, sc.token_estimate,
                       s.name AS source_name, s.source_type AS source_type,
                       bm25(source_chunks_fts) AS rank
                FROM source_chunks_fts
                JOIN source_chunks sc ON sc.id = source_chunks_fts.rowid
                JOIN sources s ON s.id = sc.source_id
                WHERE source_chunks_fts MATCH ? AND s.project_id = ?
                ORDER BY rank ASC
                LIMIT ?
                """,
                (fts_query, project_id, limit),
            ).fetchall()
            return [
                SourceSearchHit(
                    chunk=self._row_to_chunk(row),
                    source_name=row["source_name"],
                    source_type=SourceType(row["source_type"]),
                    rank=float(row["rank"]),
                )
                for row in rows
            ]

    def delete(self, source_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
            return cur.rowcount > 0
