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
from sage.storage.filestore import FileStore
from sage.storage.sqlite.connection import DatabaseManager
from sage.storage.sqlite.repos import (
    SQLiteAgentModelAssignmentRepository,
    SQLiteClientRepository,
    SQLiteIntegrationConfigRepository,
    SQLiteModelConfigRepository,
    SQLiteProjectRepository,
    SQLiteSourceRepository,
    SQLiteWorkspaceRepository,
)
from sage.storage.sqlite.workflow_repos import (
    SQLiteAgentArtifactRepository,
    SQLiteAgentExecutionRepository,
    SQLiteAnalysisRunRepository,
    SQLiteApprovalRepository,
    SQLiteDecisionRepository,
)


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_db(request: Request) -> DatabaseManager:
    db: DatabaseManager = request.app.state.db
    return db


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


def get_workspace_service(db: Annotated[DatabaseManager, Depends(get_db)]) -> WorkspaceService:
    return WorkspaceService(
        SQLiteWorkspaceRepository(db),
        integrations=SQLiteIntegrationConfigRepository(db),
        secrets=SecretResolver(),
    )


def get_client_service(db: Annotated[DatabaseManager, Depends(get_db)]) -> ClientService:
    return ClientService(SQLiteClientRepository(db), SQLiteWorkspaceRepository(db))


def get_project_service(db: Annotated[DatabaseManager, Depends(get_db)]) -> ProjectService:
    return ProjectService(
        SQLiteProjectRepository(db),
        SQLiteWorkspaceRepository(db),
        SQLiteClientRepository(db),
    )


def get_source_service(
    db: Annotated[DatabaseManager, Depends(get_db)],
    filestore: Annotated[FileStore, Depends(get_filestore)],
) -> SourceService:
    return SourceService(
        SQLiteSourceRepository(db),
        SQLiteProjectRepository(db),
        filestore,
    )


def get_model_service(
    db: Annotated[DatabaseManager, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ModelService:
    return ModelService(
        SQLiteModelConfigRepository(db),
        allowed_hosts=settings.resolved_allowed_model_hosts(),
        assignments_repo=SQLiteAgentModelAssignmentRepository(db),
    )


def get_analysis_service(db: Annotated[DatabaseManager, Depends(get_db)]) -> AnalysisService:
    return AnalysisService(
        projects=SQLiteProjectRepository(db),
        models=SQLiteModelConfigRepository(db),
        runs=SQLiteAnalysisRunRepository(db),
        executions=SQLiteAgentExecutionRepository(db),
        artifacts=SQLiteAgentArtifactRepository(db),
        approvals=SQLiteApprovalRepository(db),
        decisions=SQLiteDecisionRepository(db),
    )


def get_problem_service(
    db: Annotated[DatabaseManager, Depends(get_db)],
    filestore: Annotated[FileStore, Depends(get_filestore)],
) -> ProblemService:
    ws_repo = SQLiteWorkspaceRepository(db)
    client_repo = SQLiteClientRepository(db)
    proj_repo = SQLiteProjectRepository(db)
    return ProblemService(
        workspaces=WorkspaceService(ws_repo),
        projects=ProjectService(proj_repo, ws_repo, client_repo),
        sources=SourceService(SQLiteSourceRepository(db), proj_repo, filestore),
        analyses=get_analysis_service(db),
    )


def get_export_service(db: Annotated[DatabaseManager, Depends(get_db)]) -> ExportService:
    return ExportService(
        projects=SQLiteProjectRepository(db),
        runs=SQLiteAnalysisRunRepository(db),
        executions=SQLiteAgentExecutionRepository(db),
        artifacts=SQLiteAgentArtifactRepository(db),
    )


def get_integration_service(
    db: Annotated[DatabaseManager, Depends(get_db)],
    filestore: Annotated[FileStore, Depends(get_filestore)],
) -> IntegrationService:
    return IntegrationService(
        repo=SQLiteIntegrationConfigRepository(db),
        workspaces=SQLiteWorkspaceRepository(db),
        projects=SQLiteProjectRepository(db),
        sources=get_source_service(db, filestore),
        analyses=get_analysis_service(db),
    )
