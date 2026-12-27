"""Workspace REST endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from sage.api.deps import get_workspace_service, verify_api_key
from sage.domain.entities import Workspace
from sage.services.workspace_service import WorkspaceService

router = APIRouter(
    prefix="/workspaces",
    tags=["workspaces"],
    dependencies=[Depends(verify_api_key)],
)


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=120)
    is_personal: bool = False


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=120)


@router.get("", response_model=list[Workspace])
def list_workspaces(
    svc: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> list[Workspace]:
    return svc.list_all()


@router.post("", response_model=Workspace, status_code=status.HTTP_201_CREATED)
def create_workspace(
    body: WorkspaceCreateRequest,
    svc: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> Workspace:
    return svc.create(name=body.name, slug=body.slug, is_personal=body.is_personal)


@router.get("/{workspace_id}", response_model=Workspace)
def get_workspace(
    workspace_id: str,
    svc: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> Workspace:
    return svc.get(workspace_id)


@router.patch("/{workspace_id}", response_model=Workspace)
def update_workspace(
    workspace_id: str,
    body: WorkspaceUpdateRequest,
    svc: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> Workspace:
    return svc.update(workspace_id, name=body.name, slug=body.slug)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workspace(
    workspace_id: str,
    svc: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> None:
    svc.delete(workspace_id)
