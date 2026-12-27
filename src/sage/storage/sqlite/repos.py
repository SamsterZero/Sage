"""SQLite implementations of SAGE repositories."""

from __future__ import annotations

import json
import sqlite3

from sage.core.exceptions import ConflictError, NotFoundError, ValidationError
from sage.domain.entities import (
    Client,
    IntegrationConfiguration,
    ModelConfiguration,
    Project,
    Workspace,
)
from sage.domain.enums import IntegrationType, ProjectStatus, ProviderType, RuntimeMode
from sage.storage.sqlite.connection import DatabaseManager


def _translate_integrity_error(exc: sqlite3.IntegrityError, context: str) -> Exception:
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
            raise _translate_integrity_error(exc, "Workspace") from exc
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
            raise _translate_integrity_error(exc, "Workspace") from exc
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
            raise _translate_integrity_error(exc, "Client") from exc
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
            raise _translate_integrity_error(exc, "Client") from exc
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
            raise _translate_integrity_error(exc, "Project") from exc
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
            raise _translate_integrity_error(exc, "Project") from exc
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
        return ModelConfiguration(
            id=row["id"],
            name=row["name"],
            provider_type=ProviderType(row["provider_type"]),
            runtime_mode=RuntimeMode(row["runtime_mode"]),
            endpoint=row["endpoint"],
            model_identifier=row["model_identifier"],
            context_window=row["context_window"],
            generation_params=json.loads(row["generation_params_json"]),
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
                        is_default, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        int(config.is_default),
                        config.created_at,
                        config.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise _translate_integrity_error(exc, "ModelConfiguration") from exc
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
                        int(config.is_default),
                        config.updated_at,
                        config.id,
                    ),
                )
                if cur.rowcount == 0:
                    raise NotFoundError(f"ModelConfiguration not found: {config.id}")
        except sqlite3.IntegrityError as exc:
            raise _translate_integrity_error(exc, "ModelConfiguration") from exc
        return config

    def delete(self, config_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM model_configurations WHERE id = ?", (config_id,))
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
            raise _translate_integrity_error(exc, "IntegrationConfiguration") from exc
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
            raise _translate_integrity_error(exc, "IntegrationConfiguration") from exc
        return config

    def delete(self, config_id: str) -> bool:
        with self._db.session() as conn:
            cur = conn.execute("DELETE FROM integration_configurations WHERE id = ?", (config_id,))
            return cur.rowcount > 0
