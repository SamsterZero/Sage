"""Project REST endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from sage.api.deps import get_export_service, get_project_service, verify_api_key
from sage.domain.entities import Project
from sage.domain.enums import ProjectStatus
from sage.services.export_service import ExportFormat, ExportService
from sage.services.workspace_service import ProjectService

router = APIRouter(
    tags=["projects"],
    dependencies=[Depends(verify_api_key)],
)


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    workspace_id: str | None = None
    client_id: str | None = None
    description: str | None = None


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    status: ProjectStatus | None = None
    workspace_id: str | None = None
    client_id: str | None = None


@router.get("/projects", response_model=list[Project])
def list_all_projects(
    svc: Annotated[ProjectService, Depends(get_project_service)],
    workspace_id: Annotated[str | None, Query()] = None,
    client_id: Annotated[str | None, Query()] = None,
) -> list[Project]:
    return svc.list_all(workspace_id=workspace_id, client_id=client_id)


@router.post("/projects", response_model=Project, status_code=status.HTTP_201_CREATED)
def create_standalone_project(
    body: ProjectCreateRequest,
    svc: Annotated[ProjectService, Depends(get_project_service)],
) -> Project:
    return svc.create(
        workspace_id=body.workspace_id,
        name=body.name,
        client_id=body.client_id,
        description=body.description,
    )


@router.get("/workspaces/{workspace_id}/projects", response_model=list[Project])
def list_projects(
    workspace_id: str,
    svc: Annotated[ProjectService, Depends(get_project_service)],
    client_id: Annotated[str | None, Query()] = None,
) -> list[Project]:
    return svc.list_by_workspace(workspace_id, client_id=client_id)


@router.post(
    "/workspaces/{workspace_id}/projects",
    response_model=Project,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    workspace_id: str,
    body: ProjectCreateRequest,
    svc: Annotated[ProjectService, Depends(get_project_service)],
) -> Project:
    return svc.create(
        workspace_id=workspace_id,
        name=body.name,
        client_id=body.client_id,
        description=body.description,
    )


@router.get("/projects/{project_id}", response_model=Project)
def get_project(
    project_id: str,
    svc: Annotated[ProjectService, Depends(get_project_service)],
) -> Project:
    return svc.get(project_id)


@router.patch("/projects/{project_id}", response_model=Project)
def update_project(
    project_id: str,
    body: ProjectUpdateRequest,
    svc: Annotated[ProjectService, Depends(get_project_service)],
) -> Project:
    update_workspace = "workspace_id" in body.model_fields_set
    update_client = "client_id" in body.model_fields_set
    return svc.update(
        project_id,
        name=body.name,
        description=body.description,
        status=body.status,
        workspace_id=body.workspace_id,
        update_workspace=update_workspace,
        client_id=body.client_id,
        update_client=update_client,
    )


@router.get("/projects/{project_id}/export")
def export_project(
    project_id: str,
    svc: Annotated[ExportService, Depends(get_export_service)],
    format: Annotated[ExportFormat, Query()] = "json",
) -> Response:
    if format == "markdown":
        md = svc.export_project_markdown(project_id)
        return PlainTextResponse(content=md, media_type="text/markdown; charset=utf-8")
    payload = svc.export_project_json(project_id)
    return JSONResponse(content=payload)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    svc: Annotated[ProjectService, Depends(get_project_service)],
) -> None:
    svc.delete(project_id)
