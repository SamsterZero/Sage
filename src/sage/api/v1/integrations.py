"""Integration configuration and MOM automation REST endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from sage.api.deps import get_integration_service, verify_api_key
from sage.domain.entities import (
    AnalysisRun,
    IntegrationConfiguration,
    Project,
    Source,
    Workspace,
)
from sage.domain.enums import IntegrationType
from sage.services.integration_service import IntegrationService

router = APIRouter(
    tags=["integrations"],
    dependencies=[Depends(verify_api_key)],
)


class IntegrationCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    integration_type: IntegrationType
    config: dict[str, Any] = Field(default_factory=dict)
    secret_ref: str | None = None
    secret_value: str | None = None
    is_enabled: bool = True


class IntegrationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    config: dict[str, Any] | None = None
    secret_ref: str | None = None
    secret_value: str | None = None
    clear_secret: bool = False
    is_enabled: bool | None = None


class MomIngestRequest(BaseModel):
    transcript_json: dict[str, Any] | None = None
    transcript_markdown: str | None = None
    filename: str | None = None
    project_id: str | None = None
    workspace_id: str | None = None
    project_title: str | None = None
    client_id: str | None = None
    model_config_id: str | None = None
    start_analysis: bool = False
    auto_advance: bool = False


class MomIngestResponse(BaseModel):
    workspace: Workspace | None = None
    project: Project
    source: Source
    deduplicated: bool
    run: AnalysisRun | None = None


@router.get(
    "/workspaces/{workspace_id}/integrations",
    response_model=list[IntegrationConfiguration],
)
def list_integrations(
    workspace_id: str,
    svc: Annotated[IntegrationService, Depends(get_integration_service)],
) -> list[IntegrationConfiguration]:
    return svc.list_by_workspace(workspace_id)


@router.post(
    "/workspaces/{workspace_id}/integrations",
    response_model=IntegrationConfiguration,
    status_code=status.HTTP_201_CREATED,
)
def create_integration(
    workspace_id: str,
    body: IntegrationCreateRequest,
    svc: Annotated[IntegrationService, Depends(get_integration_service)],
) -> IntegrationConfiguration:
    return svc.create(
        workspace_id=workspace_id,
        name=body.name,
        integration_type=body.integration_type,
        config=body.config,
        secret_ref=body.secret_ref,
        secret_value=body.secret_value,
        is_enabled=body.is_enabled,
    )


@router.get("/integrations/{integration_id}", response_model=IntegrationConfiguration)
def get_integration(
    integration_id: str,
    svc: Annotated[IntegrationService, Depends(get_integration_service)],
) -> IntegrationConfiguration:
    return svc.get(integration_id)


@router.patch("/integrations/{integration_id}", response_model=IntegrationConfiguration)
def update_integration(
    integration_id: str,
    body: IntegrationUpdateRequest,
    svc: Annotated[IntegrationService, Depends(get_integration_service)],
) -> IntegrationConfiguration:
    return svc.update(
        integration_id,
        name=body.name,
        config=body.config,
        secret_ref=body.secret_ref,
        secret_value=body.secret_value,
        clear_secret=body.clear_secret,
        is_enabled=body.is_enabled,
    )


@router.delete("/integrations/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_integration(
    integration_id: str,
    svc: Annotated[IntegrationService, Depends(get_integration_service)],
) -> None:
    svc.delete(integration_id)


@router.post(
    "/integrations/mom/ingest",
    response_model=MomIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_mom_transcript(
    body: MomIngestRequest,
    svc: Annotated[IntegrationService, Depends(get_integration_service)],
) -> MomIngestResponse:
    res = svc.ingest_mom_transcript(
        transcript_json=body.transcript_json,
        transcript_markdown=body.transcript_markdown,
        filename=body.filename,
        project_id=body.project_id,
        workspace_id=body.workspace_id,
        project_title=body.project_title,
        client_id=body.client_id,
        model_config_id=body.model_config_id,
        start_analysis=body.start_analysis,
        auto_advance=body.auto_advance,
    )
    return MomIngestResponse(
        workspace=res.workspace,
        project=res.project,
        source=res.source,
        deduplicated=res.deduplicated,
        run=res.run,
    )
