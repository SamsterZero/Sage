"""PostgreSQL repository implementations for core entities and sources."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from sage.core.exceptions import ConflictError, NotFoundError
from sage.domain.entities import (
    AgentModelAssignment,
    Client,
    IntegrationConfiguration,
    ModelConfiguration,
    Project,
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
from sage.storage.postgres.connection import PostgresDatabaseManager


def ts_iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    return str(value)


def opt_ts_iso(value: Any) -> str | None:
    if value is None:
        return None
    return ts_iso(value)


def opt_uuid_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return cast(dict[str, Any], value)
    return {}


def _hash_to_bytes(hex_hash: str) -> bytes:
    return bytes.fromhex(hex_hash)


def _bytes_to_hash(raw: Any) -> str:
    if isinstance(raw, bytes):
        return raw.hex()
    if isinstance(raw, bytearray):
        return bytes(raw).hex()
    if isinstance(raw, memoryview):
        return raw.tobytes().hex()
    return str(raw)


class PostgresWorkspaceRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> Workspace:
        return Workspace(
            id=str(row["id"]),
            name=str(row["name"]),
            slug=str(row["slug"]),
            is_personal=bool(row["is_personal"]),
            created_at=ts_iso(row["created_at"]),
            updated_at=ts_iso(row["updated_at"]),
        )

    def create(self, workspace: Workspace) -> Workspace:
        try:
            with self._db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO workspaces (id, name, slug, is_personal, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        workspace.id,
                        workspace.name,
                        workspace.slug,
                        workspace.is_personal,
                        workspace.created_at,
                        workspace.updated_at,
                    ),
                )
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Workspace conflict: {exc}") from exc
        return workspace

    def get(self, workspace_id: str) -> Workspace | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM workspaces WHERE id = %s",
                (workspace_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def get_by_slug(self, slug: str) -> Workspace | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM workspaces WHERE slug = %s",
                (slug,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def list_all(self) -> list[Workspace]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM workspaces ORDER BY is_personal DESC, created_at ASC"
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def update(self, workspace: Workspace) -> Workspace:
        try:
            with self._db.transaction() as conn:
                cur = conn.execute(
                    """
                    UPDATE workspaces
                    SET name = %s, slug = %s, is_personal = %s, updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        workspace.name,
                        workspace.slug,
                        workspace.is_personal,
                        workspace.updated_at,
                        workspace.id,
                    ),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"Workspace not found: {workspace.id}")
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Workspace update conflict: {exc}") from exc
        return workspace

    def delete(self, workspace_id: str) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute("DELETE FROM workspaces WHERE id = %s", (workspace_id,))
            return cur.rowcount > 0


class PostgresClientRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> Client:
        return Client(
            id=str(row["id"]),
            workspace_id=opt_uuid_str(row["workspace_id"]),
            name=str(row["name"]),
            notes=cast(str | None, row["notes"]),
            created_at=ts_iso(row["created_at"]),
            updated_at=ts_iso(row["updated_at"]),
        )

    def create(self, client: Client) -> Client:
        try:
            with self._db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO clients (id, workspace_id, name, notes, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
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
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Client conflict: {exc}") from exc
        return client

    def get(self, client_id: str) -> Client | None:
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM clients WHERE id = %s", (client_id,)).fetchone()
        return self._row_to_entity(row) if row else None

    def list_by_workspace(self, workspace_id: str) -> list[Client]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM clients WHERE workspace_id = %s ORDER BY created_at ASC",
                (workspace_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def list_all(self, workspace_id: str | None = None) -> list[Client]:
        if workspace_id is not None:
            return self.list_by_workspace(workspace_id)
        with self._db.connection() as conn:
            rows = conn.execute("SELECT * FROM clients ORDER BY created_at ASC").fetchall()
        return [self._row_to_entity(r) for r in rows]

    def update(self, client: Client) -> Client:
        try:
            with self._db.transaction() as conn:
                cur = conn.execute(
                    """
                    UPDATE clients SET workspace_id = %s, name = %s, notes = %s, updated_at = %s
                    WHERE id = %s
                    """,
                    (client.workspace_id, client.name, client.notes, client.updated_at, client.id),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"Client not found: {client.id}")
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Client update conflict: {exc}") from exc
        return client

    def delete(self, client_id: str) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute("DELETE FROM clients WHERE id = %s", (client_id,))
            return cur.rowcount > 0


class PostgresProjectRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> Project:
        return Project(
            id=str(row["id"]),
            workspace_id=opt_uuid_str(row["workspace_id"]),
            client_id=opt_uuid_str(row["client_id"]),
            name=str(row["name"]),
            description=cast(str | None, row["description"]),
            status=ProjectStatus(str(row["status"])),
            created_at=ts_iso(row["created_at"]),
            updated_at=ts_iso(row["updated_at"]),
        )

    def create(self, project: Project) -> Project:
        try:
            with self._db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO projects (
                        id, workspace_id, client_id, name,
                        description, status, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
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
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Project constraint violation: {exc}") from exc
        return project

    def get(self, project_id: str) -> Project | None:
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = %s", (project_id,)).fetchone()
        return self._row_to_entity(row) if row else None

    def list_by_workspace(self, workspace_id: str, client_id: str | None = None) -> list[Project]:
        with self._db.connection() as conn:
            if client_id is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM projects
                    WHERE workspace_id = %s AND client_id = %s
                    ORDER BY updated_at DESC
                    """,
                    (workspace_id, client_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM projects WHERE workspace_id = %s ORDER BY updated_at DESC",
                    (workspace_id,),
                ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def list_all(
        self, workspace_id: str | None = None, client_id: str | None = None
    ) -> list[Project]:
        with self._db.connection() as conn:
            if workspace_id is not None and client_id is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM projects
                    WHERE workspace_id = %s AND client_id = %s
                    ORDER BY updated_at DESC
                    """,
                    (workspace_id, client_id),
                ).fetchall()
            elif workspace_id is not None:
                rows = conn.execute(
                    "SELECT * FROM projects WHERE workspace_id = %s ORDER BY updated_at DESC",
                    (workspace_id,),
                ).fetchall()
            elif client_id is not None:
                rows = conn.execute(
                    "SELECT * FROM projects WHERE client_id = %s ORDER BY updated_at DESC",
                    (client_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [self._row_to_entity(r) for r in rows]

    def update(self, project: Project) -> Project:
        try:
            with self._db.transaction() as conn:
                cur = conn.execute(
                    """
                    UPDATE projects
                    SET workspace_id = %s, client_id = %s, name = %s,
                        description = %s, status = %s, updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        project.workspace_id,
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
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Project update constraint violation: {exc}") from exc
        return project

    def delete(self, project_id: str) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute("DELETE FROM projects WHERE id = %s", (project_id,))
            return cur.rowcount > 0


class PostgresModelConfigRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> ModelConfiguration:
        from sage.domain.entities import ProviderCapabilities

        secret_ref = cast(str | None, row.get("secret_ref"))
        cap_raw = as_dict(row.get("capabilities_json"))
        capabilities = (
            ProviderCapabilities.model_validate(cap_raw) if cap_raw else ProviderCapabilities()
        )
        return ModelConfiguration(
            id=str(row["id"]),
            name=str(row["name"]),
            provider_type=ProviderType(str(row["provider_type"])),
            runtime_mode=RuntimeMode(str(row["runtime_mode"])),
            endpoint=str(row["endpoint"]),
            model_identifier=str(row["model_identifier"]),
            context_window=int(row["context_window"]),
            generation_params=as_dict(row["generation_params_json"]),
            secret_ref=secret_ref,
            has_api_key=bool(secret_ref),
            capabilities=capabilities,
            provider_config=as_dict(row.get("provider_config_json")),
            is_default=bool(row["is_default"]),
            created_at=ts_iso(row["created_at"]),
            updated_at=ts_iso(row["updated_at"]),
        )

    def create(self, config: ModelConfiguration) -> ModelConfiguration:
        try:
            with self._db.transaction() as conn:
                if config.is_default:
                    conn.execute(
                        "UPDATE model_configurations SET is_default = FALSE WHERE is_default = TRUE"
                    )
                conn.execute(
                    """
                    INSERT INTO model_configurations (
                        id, name, provider_type, runtime_mode, endpoint, model_identifier,
                        context_window, generation_params_json, secret_ref,
                        capabilities_json, provider_config_json, is_default, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        config.id,
                        config.name,
                        config.provider_type.value,
                        config.runtime_mode.value,
                        config.endpoint,
                        config.model_identifier,
                        config.context_window,
                        Jsonb(config.generation_params),
                        config.secret_ref,
                        Jsonb(config.capabilities.model_dump(mode="json")),
                        Jsonb(config.provider_config),
                        config.is_default,
                        config.created_at,
                        config.updated_at,
                    ),
                )
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Model configuration conflict: {exc}") from exc
        return config

    def get(self, config_id: str) -> ModelConfiguration | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM model_configurations WHERE id = %s",
                (config_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def get_default(self) -> ModelConfiguration | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM model_configurations WHERE is_default = TRUE LIMIT 1"
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def list_all(self) -> list[ModelConfiguration]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM model_configurations ORDER BY is_default DESC, name ASC"
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def update(self, config: ModelConfiguration) -> ModelConfiguration:
        try:
            with self._db.transaction() as conn:
                if config.is_default:
                    conn.execute(
                        """
                        UPDATE model_configurations SET is_default = FALSE
                        WHERE is_default = TRUE AND id <> %s
                        """,
                        (config.id,),
                    )
                cur = conn.execute(
                    """
                    UPDATE model_configurations
                    SET name = %s, provider_type = %s, runtime_mode = %s,
                        endpoint = %s, model_identifier = %s, context_window = %s,
                        generation_params_json = %s, secret_ref = %s,
                        capabilities_json = %s, provider_config_json = %s,
                        is_default = %s, updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        config.name,
                        config.provider_type.value,
                        config.runtime_mode.value,
                        config.endpoint,
                        config.model_identifier,
                        config.context_window,
                        Jsonb(config.generation_params),
                        config.secret_ref,
                        Jsonb(config.capabilities.model_dump(mode="json")),
                        Jsonb(config.provider_config),
                        config.is_default,
                        config.updated_at,
                        config.id,
                    ),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"ModelConfiguration not found: {config.id}")
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Model configuration update conflict: {exc}") from exc
        return config

    def patch(self, config_id: str, updates: dict[str, Any]) -> ModelConfiguration:
        from sage.domain.entities import ProviderCapabilities

        existing = self.get(config_id)
        if existing is None:
            raise NotFoundError(f"ModelConfiguration not found: {config_id}")

        column_values: dict[str, Any] = {}
        for key, value in updates.items():
            if key in {"name", "endpoint", "model_identifier", "context_window", "secret_ref"}:
                column_values[key] = value
            elif key in {"provider_type", "runtime_mode"}:
                column_values[key] = value.value if hasattr(value, "value") else str(value)
            elif key == "is_default":
                column_values[key] = bool(value)
            elif key == "generation_params":
                column_values["generation_params_json"] = Jsonb(value)
            elif key == "capabilities":
                cap_dict = (
                    value.model_dump(mode="json")
                    if isinstance(value, ProviderCapabilities)
                    else dict(value)
                )
                column_values["capabilities_json"] = Jsonb(cap_dict)
            elif key == "provider_config":
                column_values["provider_config_json"] = Jsonb(value)
            elif key == "updated_at":
                column_values["updated_at"] = value

        if not column_values:
            return existing

        try:
            with self._db.transaction() as conn:
                if column_values.get("is_default") is True:
                    conn.execute(
                        """
                        UPDATE model_configurations SET is_default = FALSE
                        WHERE is_default = TRUE AND id <> %s
                        """,
                        (config_id,),
                    )
                assignments = sql.SQL(", ").join(
                    sql.SQL("{} = %s").format(sql.Identifier(col)) for col in column_values
                )
                query = sql.SQL("UPDATE model_configurations SET {} WHERE id = %s").format(
                    assignments
                )
                params = [*column_values.values(), config_id]
                cur = conn.execute(query, tuple(params))
                if cur.rowcount == 0:
                    raise NotFoundError(f"ModelConfiguration not found: {config_id}")
                row = conn.execute(
                    "SELECT * FROM model_configurations WHERE id = %s",
                    (config_id,),
                ).fetchone()
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Model configuration update conflict: {exc}") from exc

        assert row is not None
        return self._row_to_entity(row)

    def delete(self, config_id: str) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute("DELETE FROM model_configurations WHERE id = %s", (config_id,))
            return cur.rowcount > 0


class PostgresAgentModelAssignmentRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> AgentModelAssignment:
        return AgentModelAssignment(
            agent_name=AgentName(str(row["agent_name"])),
            model_config_id=str(row["model_config_id"]),
            updated_at=ts_iso(row["updated_at"]),
        )

    def list_all(self) -> list[AgentModelAssignment]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_model_assignments ORDER BY agent_name ASC"
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def get(self, agent_name: AgentName) -> AgentModelAssignment | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM agent_model_assignments WHERE agent_name = %s",
                (agent_name.value,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def upsert(self, assignment: AgentModelAssignment) -> AgentModelAssignment:
        with self._db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO agent_model_assignments (agent_name, model_config_id, updated_at)
                VALUES (%s, %s, %s)
                ON CONFLICT(agent_name) DO UPDATE SET
                    model_config_id = EXCLUDED.model_config_id,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    assignment.agent_name.value,
                    assignment.model_config_id,
                    assignment.updated_at,
                ),
            )
        return assignment

    def delete(self, agent_name: AgentName) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM agent_model_assignments WHERE agent_name = %s",
                (agent_name.value,),
            )
            return cur.rowcount > 0


class PostgresIntegrationConfigRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> IntegrationConfiguration:
        return IntegrationConfiguration(
            id=str(row["id"]),
            workspace_id=str(row["workspace_id"]),
            name=str(row["name"]),
            integration_type=IntegrationType(str(row["integration_type"])),
            config=as_dict(row["config_json"]),
            secret_ref=cast(str | None, row["secret_ref"]),
            is_enabled=bool(row["is_enabled"]),
            created_at=ts_iso(row["created_at"]),
            updated_at=ts_iso(row["updated_at"]),
        )

    def create(self, config: IntegrationConfiguration) -> IntegrationConfiguration:
        with self._db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO integration_configurations (
                    id, workspace_id, name, integration_type, config_json,
                    secret_ref, is_enabled, created_at, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    config.id,
                    config.workspace_id,
                    config.name,
                    config.integration_type.value,
                    Jsonb(config.config),
                    config.secret_ref,
                    config.is_enabled,
                    config.created_at,
                    config.updated_at,
                ),
            )
        return config

    def get(self, config_id: str) -> IntegrationConfiguration | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM integration_configurations WHERE id = %s",
                (config_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def list_by_workspace(self, workspace_id: str) -> list[IntegrationConfiguration]:
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM integration_configurations
                WHERE workspace_id = %s ORDER BY name ASC
                """,
                (workspace_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def update(self, config: IntegrationConfiguration) -> IntegrationConfiguration:
        with self._db.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE integration_configurations
                SET name = %s, config_json = %s, secret_ref = %s, is_enabled = %s, updated_at = %s
                WHERE id = %s
                """,
                (
                    config.name,
                    Jsonb(config.config),
                    config.secret_ref,
                    config.is_enabled,
                    config.updated_at,
                    config.id,
                ),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"IntegrationConfiguration not found: {config.id}")
        return config

    def delete(self, config_id: str) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM integration_configurations WHERE id = %s",
                (config_id,),
            )
            return cur.rowcount > 0


class PostgresSourceRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_source(row: dict[str, Any]) -> Source:
        return Source(
            id=str(row["id"]),
            project_id=str(row["project_id"]),
            name=str(row["name"]),
            source_type=SourceType(str(row["source_type"])),
            file_path=cast(str | None, row["file_path"]),
            content_hash=_bytes_to_hash(row["content_hash"]),
            processing_status=ProcessingStatus(str(row["processing_status"])),
            metadata=as_dict(row["metadata_json"]),
            imported_at=ts_iso(row["imported_at"]),
        )

    @staticmethod
    def _row_to_chunk(row: dict[str, Any]) -> SourceChunk:
        return SourceChunk(
            id=int(row["id"]),
            source_id=str(row["source_id"]),
            chunk_index=int(row["chunk_index"]),
            content=str(row["content"]),
            location=as_dict(row["location_json"]),
            token_estimate=int(row["token_estimate"]),
        )

    def create_with_chunks(
        self, source: Source, chunks: list[SourceChunk]
    ) -> tuple[Source, list[SourceChunk]]:
        stored_chunks: list[SourceChunk] = []
        try:
            with self._db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO sources (
                        id, project_id, name, source_type, file_path,
                        content_hash, processing_status, metadata_json, imported_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        source.id,
                        source.project_id,
                        source.name,
                        source.source_type.value,
                        source.file_path,
                        _hash_to_bytes(source.content_hash),
                        source.processing_status.value,
                        Jsonb(source.metadata),
                        source.imported_at,
                    ),
                )
                if chunks:
                    with conn.cursor() as cur:
                        cur.executemany(
                            """
                            INSERT INTO source_chunks
                                (source_id, chunk_index, content, location_json, token_estimate)
                            VALUES (%s, %s, %s, %s, %s)
                            RETURNING id
                            """,
                            [
                                (
                                    source.id,
                                    ch.chunk_index,
                                    ch.content,
                                    Jsonb(ch.location),
                                    ch.token_estimate,
                                )
                                for ch in chunks
                            ],
                            returning=True,
                        )
                        for ch in chunks:
                            row = cur.fetchone()
                            assert row is not None
                            stored_chunks.append(ch.model_copy(update={"id": int(row["id"])}))
                            cur.nextset()
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Duplicate or invalid source: {exc}") from exc
        return source, stored_chunks

    def get(self, source_id: str) -> Source | None:
        with self._db.connection() as conn:
            row = conn.execute("SELECT * FROM sources WHERE id = %s", (source_id,)).fetchone()
        return self._row_to_source(row) if row else None

    def get_by_hash(self, project_id: str, content_hash: str) -> Source | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM sources WHERE project_id = %s AND content_hash = %s",
                (project_id, _hash_to_bytes(content_hash)),
            ).fetchone()
        return self._row_to_source(row) if row else None

    def list_by_project(self, project_id: str) -> list[Source]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM sources WHERE project_id = %s ORDER BY imported_at DESC",
                (project_id,),
            ).fetchall()
        return [self._row_to_source(r) for r in rows]

    def list_chunks(self, source_id: str) -> list[SourceChunk]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM source_chunks WHERE source_id = %s ORDER BY chunk_index ASC",
                (source_id,),
            ).fetchall()
        return [self._row_to_chunk(r) for r in rows]

    def search_chunks(self, project_id: str, query: str, limit: int = 20) -> list[SourceSearchHit]:
        cleaned = query.strip()
        if not cleaned:
            return []
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    sc.id,
                    sc.source_id,
                    sc.chunk_index,
                    sc.content,
                    sc.location_json,
                    sc.token_estimate,
                    s.name AS source_name,
                    s.source_type AS source_type,
                    -ts_rank_cd(sc.content_tsv, websearch_to_tsquery('english', %s)) AS rank
                FROM source_chunks sc
                JOIN sources s ON s.id = sc.source_id
                WHERE s.project_id = %s
                  AND sc.content_tsv @@ websearch_to_tsquery('english', %s)
                ORDER BY rank ASC
                LIMIT %s
                """,
                (cleaned, project_id, cleaned, limit),
            ).fetchall()
        return [
            SourceSearchHit(
                chunk=self._row_to_chunk(r),
                source_name=str(r["source_name"]),
                source_type=SourceType(str(r["source_type"])),
                rank=float(r["rank"]),
            )
            for r in rows
        ]

    def delete(self, source_id: str) -> bool:
        with self._db.transaction() as conn:
            cur = conn.execute("DELETE FROM sources WHERE id = %s", (source_id,))
            return cur.rowcount > 0
