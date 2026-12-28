"""FastAPI dependency injection and optional API-key authentication."""

from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from sage.core.config import Settings
from sage.core.security import SecretResolver
from sage.services.analysis_service import AnalysisService
from sage.services.export_service import ExportService
from sage.services.integration_service import IntegrationService
from sage.services.model_service import ModelService
from sage.services.problem_service import ProblemService
from sage.services.source_service import SourceService
from sage.services.workspace_service import ClientService, ProjectService, WorkspaceService
from sage.storage.factory import DatabaseBackend, RepositoryBundle, create_repositories
from sage.storage.filestore import FileStore


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_db(request: Request) -> DatabaseBackend:
    db: DatabaseBackend = request.app.state.db
    return db


def get_repos(db: Annotated[DatabaseBackend, Depends(get_db)]) -> RepositoryBundle:
    return create_repositories(db)


def get_filestore(request: Request) -> FileStore:
    filestore: FileStore = request.app.state.filestore
    return filestore


def verify_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Enforce Bearer token auth when SAGE_API_KEY is configured."""
    if not settings.api_key:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    token = authorization.removeprefix("Bearer ").strip()
    if not secrets.compare_digest(token, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )


def get_workspace_service(
    repos: Annotated[RepositoryBundle, Depends(get_repos)],
) -> WorkspaceService:
    return WorkspaceService(
        repos.workspaces,
        integrations=repos.integrations,
        secrets=SecretResolver(),
    )


def get_client_service(repos: Annotated[RepositoryBundle, Depends(get_repos)]) -> ClientService:
    return ClientService(repos.clients, repos.workspaces, repos.projects)


def get_project_service(repos: Annotated[RepositoryBundle, Depends(get_repos)]) -> ProjectService:
    return ProjectService(repos.projects, repos.workspaces, repos.clients)


def get_source_service(
    repos: Annotated[RepositoryBundle, Depends(get_repos)],
    filestore: Annotated[FileStore, Depends(get_filestore)],
) -> SourceService:
    return SourceService(repos.sources, repos.projects, filestore)


def get_model_service(
    repos: Annotated[RepositoryBundle, Depends(get_repos)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ModelService:
    return ModelService(
        repos.models,
        allowed_hosts=settings.resolved_allowed_model_hosts(),
        assignments_repo=repos.assignments,
    )


def get_analysis_service(
    repos: Annotated[RepositoryBundle, Depends(get_repos)],
) -> AnalysisService:
    return AnalysisService(
        projects=repos.projects,
        models=repos.models,
        runs=repos.runs,
        executions=repos.executions,
        artifacts=repos.artifacts,
        approvals=repos.approvals,
        decisions=repos.decisions,
    )


def get_problem_service(
    repos: Annotated[RepositoryBundle, Depends(get_repos)],
    filestore: Annotated[FileStore, Depends(get_filestore)],
) -> ProblemService:
    return ProblemService(
        workspaces=WorkspaceService(repos.workspaces),
        projects=ProjectService(repos.projects, repos.workspaces, repos.clients),
        sources=SourceService(repos.sources, repos.projects, filestore),
        analyses=get_analysis_service(repos),
    )


def get_export_service(repos: Annotated[RepositoryBundle, Depends(get_repos)]) -> ExportService:
    return ExportService(
        projects=repos.projects,
        runs=repos.runs,
        executions=repos.executions,
        artifacts=repos.artifacts,
    )


def get_integration_service(
    repos: Annotated[RepositoryBundle, Depends(get_repos)],
    filestore: Annotated[FileStore, Depends(get_filestore)],
) -> IntegrationService:
    return IntegrationService(
        repo=repos.integrations,
        workspaces=repos.workspaces,
        projects=repos.projects,
        sources=SourceService(repos.sources, repos.projects, filestore),
        analyses=get_analysis_service(repos),
        clients=repos.clients,
    )
