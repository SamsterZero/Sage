"""Application services for workspaces, clients, and projects."""

from __future__ import annotations

import re

from sage.core.exceptions import NotFoundError, ValidationError
from sage.core.security import SecretResolver, new_id, utc_now_iso
from sage.domain.entities import Client, Project, Workspace
from sage.domain.enums import ProjectStatus
from sage.storage.repositories import (
    ClientRepository,
    IntegrationConfigRepository,
    ProjectRepository,
    WorkspaceRepository,
)

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _normalize_slug(name: str, slug: str | None) -> str:
    candidate = (slug or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")).strip()
    if not candidate or not _SLUG_RE.match(candidate):
        raise ValidationError(f"Invalid workspace slug: {candidate!r}")
    return candidate


class WorkspaceService:
    def __init__(
        self,
        repo: WorkspaceRepository,
        integrations: IntegrationConfigRepository | None = None,
        secrets: SecretResolver | None = None,
    ) -> None:
        self._repo = repo
        self._integrations = integrations
        self._secrets = secrets

    def create(self, name: str, slug: str | None = None, is_personal: bool = False) -> Workspace:
        ts = utc_now_iso()
        ws = Workspace(
            id=new_id(),
            name=name.strip(),
            slug=_normalize_slug(name, slug),
            is_personal=is_personal,
            created_at=ts,
            updated_at=ts,
        )
        return self._repo.create(ws)

    def get(self, workspace_id: str) -> Workspace:
        ws = self._repo.get(workspace_id)
        if ws is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        return ws

    def list_all(self) -> list[Workspace]:
        return self._repo.list_all()

    def update(
        self, workspace_id: str, name: str | None = None, slug: str | None = None
    ) -> Workspace:
        existing = self.get(workspace_id)
        updated = existing.model_copy(
            update={
                "name": name.strip() if name is not None else existing.name,
                "slug": _normalize_slug(existing.name, slug) if slug is not None else existing.slug,
                "updated_at": utc_now_iso(),
            }
        )
        return self._repo.update(updated)

    def delete(self, workspace_id: str) -> None:
        if self._integrations is not None and self._secrets is not None:
            for cfg in self._integrations.list_by_workspace(workspace_id):
                owned_ref = f"sage_integration_{cfg.id}"
                if cfg.secret_ref == owned_ref:
                    self._secrets.delete_local_secret(owned_ref)
        if not self._repo.delete(workspace_id):
            raise NotFoundError(f"Workspace not found: {workspace_id}")


class ClientService:
    def __init__(
        self,
        repo: ClientRepository,
        workspace_repo: WorkspaceRepository,
        project_repo: ProjectRepository | None = None,
    ) -> None:
        self._repo = repo
        self._workspaces = workspace_repo
        self._projects = project_repo

    def create(
        self, workspace_id: str | None = None, name: str = "", notes: str | None = None
    ) -> Client:
        if workspace_id is not None and self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        ts = utc_now_iso()
        client = Client(
            id=new_id(),
            workspace_id=workspace_id,
            name=name.strip(),
            notes=notes,
            created_at=ts,
            updated_at=ts,
        )
        return self._repo.create(client)

    def get(self, client_id: str) -> Client:
        client = self._repo.get(client_id)
        if client is None:
            raise NotFoundError(f"Client not found: {client_id}")
        return client

    def list_by_workspace(self, workspace_id: str) -> list[Client]:
        if self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        return self._repo.list_by_workspace(workspace_id)

    def list_all(self, workspace_id: str | None = None) -> list[Client]:
        if workspace_id is not None and self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        return self._repo.list_all(workspace_id=workspace_id)

    def update(
        self,
        client_id: str,
        name: str | None = None,
        notes: str | None = None,
        workspace_id: str | None = None,
        update_workspace: bool = False,
    ) -> Client:
        existing = self.get(client_id)
        new_workspace_id = workspace_id if update_workspace else existing.workspace_id
        if (
            update_workspace
            and new_workspace_id is not None
            and self._workspaces.get(new_workspace_id) is None
        ):
            raise NotFoundError(f"Workspace not found: {new_workspace_id}")
        now = utc_now_iso()
        updated = existing.model_copy(
            update={
                "workspace_id": new_workspace_id,
                "name": name.strip() if name is not None else existing.name,
                "notes": notes if notes is not None else existing.notes,
                "updated_at": now,
            }
        )
        saved = self._repo.update(updated)
        if (
            update_workspace
            and new_workspace_id != existing.workspace_id
            and self._projects is not None
        ):
            for proj in self._projects.list_all(client_id=client_id):
                self._projects.update(
                    proj.model_copy(update={"workspace_id": new_workspace_id, "updated_at": now})
                )
        return saved

    def delete(self, client_id: str) -> None:
        if not self._repo.delete(client_id):
            raise NotFoundError(f"Client not found: {client_id}")


class ProjectService:
    def __init__(
        self,
        repo: ProjectRepository,
        workspace_repo: WorkspaceRepository,
        client_repo: ClientRepository,
    ) -> None:
        self._repo = repo
        self._workspaces = workspace_repo
        self._clients = client_repo

    def create(
        self,
        workspace_id: str | None = None,
        name: str = "",
        client_id: str | None = None,
        description: str | None = None,
    ) -> Project:
        if workspace_id is not None and self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        resolved_workspace_id = workspace_id
        if client_id is not None:
            client = self._clients.get(client_id)
            if client is None:
                raise NotFoundError(f"Client not found: {client_id}")
            if resolved_workspace_id is None:
                resolved_workspace_id = client.workspace_id
            elif client.workspace_id != resolved_workspace_id:
                raise ValidationError("Client does not belong to the target workspace")
        ts = utc_now_iso()
        project = Project(
            id=new_id(),
            workspace_id=resolved_workspace_id,
            client_id=client_id,
            name=name.strip(),
            description=description,
            status=ProjectStatus.ACTIVE,
            created_at=ts,
            updated_at=ts,
        )
        return self._repo.create(project)

    def get(self, project_id: str) -> Project:
        project = self._repo.get(project_id)
        if project is None:
            raise NotFoundError(f"Project not found: {project_id}")
        return project

    def list_by_workspace(self, workspace_id: str, client_id: str | None = None) -> list[Project]:
        if self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        return self._repo.list_by_workspace(workspace_id, client_id=client_id)

    def list_all(
        self, workspace_id: str | None = None, client_id: str | None = None
    ) -> list[Project]:
        if workspace_id is not None and self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        if client_id is not None and self._clients.get(client_id) is None:
            raise NotFoundError(f"Client not found: {client_id}")
        return self._repo.list_all(workspace_id=workspace_id, client_id=client_id)

    def update(
        self,
        project_id: str,
        name: str | None = None,
        description: str | None = None,
        status: ProjectStatus | None = None,
        workspace_id: str | None = None,
        update_workspace: bool = False,
        client_id: str | None = None,
        update_client: bool = False,
    ) -> Project:
        existing = self.get(project_id)
        new_workspace_id = workspace_id if update_workspace else existing.workspace_id
        if (
            update_workspace
            and new_workspace_id is not None
            and self._workspaces.get(new_workspace_id) is None
        ):
            raise NotFoundError(f"Workspace not found: {new_workspace_id}")

        new_client_id = client_id if update_client else existing.client_id
        if new_client_id is not None:
            client = self._clients.get(new_client_id)
            if client is None:
                raise NotFoundError(f"Client not found: {new_client_id}")
            if (
                not update_workspace
                and new_workspace_id is None
                and client.workspace_id is not None
            ):
                new_workspace_id = client.workspace_id
            elif client.workspace_id != new_workspace_id:
                raise ValidationError("Client does not belong to the project's workspace")
        updated = existing.model_copy(
            update={
                "workspace_id": new_workspace_id,
                "name": name.strip() if name is not None else existing.name,
                "description": description if description is not None else existing.description,
                "status": status if status is not None else existing.status,
                "client_id": new_client_id,
                "updated_at": utc_now_iso(),
            }
        )
        return self._repo.update(updated)

    def delete(self, project_id: str) -> None:
        if not self._repo.delete(project_id):
            raise NotFoundError(f"Project not found: {project_id}")
