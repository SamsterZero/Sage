"""Client REST endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field

from sage.api.deps import get_client_service, verify_api_key
from sage.domain.entities import Client
from sage.services.workspace_service import ClientService

router = APIRouter(
    tags=["clients"],
    dependencies=[Depends(verify_api_key)],
)


class ClientCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    notes: str | None = None
    workspace_id: str | None = None


class ClientUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    notes: str | None = None
    workspace_id: str | None = None


@router.get("/clients", response_model=list[Client])
def list_all_clients(
    svc: Annotated[ClientService, Depends(get_client_service)],
    workspace_id: Annotated[str | None, Query()] = None,
) -> list[Client]:
    return svc.list_all(workspace_id=workspace_id)


@router.post("/clients", response_model=Client, status_code=status.HTTP_201_CREATED)
def create_standalone_client(
    body: ClientCreateRequest,
    svc: Annotated[ClientService, Depends(get_client_service)],
) -> Client:
    return svc.create(workspace_id=body.workspace_id, name=body.name, notes=body.notes)


@router.get("/workspaces/{workspace_id}/clients", response_model=list[Client])
def list_clients(
    workspace_id: str,
    svc: Annotated[ClientService, Depends(get_client_service)],
) -> list[Client]:
    return svc.list_by_workspace(workspace_id)


@router.post(
    "/workspaces/{workspace_id}/clients",
    response_model=Client,
    status_code=status.HTTP_201_CREATED,
)
def create_client(
    workspace_id: str,
    body: ClientCreateRequest,
    svc: Annotated[ClientService, Depends(get_client_service)],
) -> Client:
    return svc.create(workspace_id=workspace_id, name=body.name, notes=body.notes)


@router.get("/clients/{client_id}", response_model=Client)
def get_client(
    client_id: str,
    svc: Annotated[ClientService, Depends(get_client_service)],
) -> Client:
    return svc.get(client_id)


@router.patch("/clients/{client_id}", response_model=Client)
def update_client(
    client_id: str,
    body: ClientUpdateRequest,
    svc: Annotated[ClientService, Depends(get_client_service)],
) -> Client:
    update_workspace = "workspace_id" in body.model_fields_set
    return svc.update(
        client_id,
        name=body.name,
        notes=body.notes,
        workspace_id=body.workspace_id,
        update_workspace=update_workspace,
    )


@router.delete("/clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(
    client_id: str,
    svc: Annotated[ClientService, Depends(get_client_service)],
) -> None:
    svc.delete(client_id)
