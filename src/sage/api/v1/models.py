"""Model configuration, provider discovery, health, and agent assignment REST endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from sage.api.deps import get_model_service, verify_api_key
from sage.domain.entities import (
    AgentModelAssignment,
    ModelConfiguration,
    ProviderCapabilities,
)
from sage.domain.enums import AgentName, ProviderType, RuntimeMode
from sage.providers.base import ModelHealth, ProviderDescriptor
from sage.services.model_service import ModelService

router = APIRouter(
    prefix="/models",
    tags=["models"],
    dependencies=[Depends(verify_api_key)],
)


class ModelConfigCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider_type: ProviderType = ProviderType.OLLAMA
    runtime_mode: RuntimeMode = RuntimeMode.EXTERNAL
    endpoint: str | None = None
    model_identifier: str = Field(min_length=1)
    context_window: int = Field(default=8192, gt=0)
    generation_params: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False
    api_key: str | None = None
    secret_ref: str | None = None
    capabilities: ProviderCapabilities | None = None
    provider_config: dict[str, Any] = Field(default_factory=dict)


class ModelConfigUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    provider_type: ProviderType | None = None
    runtime_mode: RuntimeMode | None = None
    endpoint: str | None = Field(default=None, min_length=1)
    model_identifier: str | None = Field(default=None, min_length=1)
    context_window: int | None = Field(default=None, gt=0)
    generation_params: dict[str, Any] | None = None
    is_default: bool | None = None
    api_key: str | None = None
    secret_ref: str | None = None
    clear_api_key: bool = False
    capabilities: ProviderCapabilities | None = None
    provider_config: dict[str, Any] | None = None


class AgentAssignmentRequest(BaseModel):
    model_config_id: str = Field(min_length=1)


@router.get("/providers", response_model=list[ProviderDescriptor])
def list_providers(
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> list[ProviderDescriptor]:
    return svc.list_providers()


@router.get("/assignments", response_model=list[AgentModelAssignment])
def list_agent_assignments(
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> list[AgentModelAssignment]:
    return svc.list_agent_assignments()


@router.put("/assignments/{agent_name}", response_model=AgentModelAssignment)
def set_agent_assignment(
    agent_name: AgentName,
    body: AgentAssignmentRequest,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> AgentModelAssignment:
    return svc.set_agent_assignment(agent_name, body.model_config_id)


@router.delete("/assignments/{agent_name}", status_code=status.HTTP_204_NO_CONTENT)
def clear_agent_assignment(
    agent_name: AgentName,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> None:
    svc.clear_agent_assignment(agent_name)


@router.get("", response_model=list[ModelConfiguration])
def list_models(
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> list[ModelConfiguration]:
    return svc.list_all()


@router.post("", response_model=ModelConfiguration, status_code=status.HTTP_201_CREATED)
def create_model(
    body: ModelConfigCreateRequest,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> ModelConfiguration:
    return svc.create(
        name=body.name,
        provider_type=body.provider_type,
        runtime_mode=body.runtime_mode,
        endpoint=body.endpoint,
        model_identifier=body.model_identifier,
        context_window=body.context_window,
        generation_params=body.generation_params,
        is_default=body.is_default,
        api_key=body.api_key,
        secret_ref=body.secret_ref,
        capabilities=body.capabilities,
        provider_config=body.provider_config,
    )


@router.get("/{model_id}", response_model=ModelConfiguration)
def get_model(
    model_id: str,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> ModelConfiguration:
    return svc.get(model_id)


@router.patch("/{model_id}", response_model=ModelConfiguration)
def update_model(
    model_id: str,
    body: ModelConfigUpdateRequest,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> ModelConfiguration:
    return svc.update(
        model_id,
        name=body.name,
        provider_type=body.provider_type,
        runtime_mode=body.runtime_mode,
        endpoint=body.endpoint,
        model_identifier=body.model_identifier,
        context_window=body.context_window,
        generation_params=body.generation_params,
        is_default=body.is_default,
        api_key=body.api_key,
        secret_ref=body.secret_ref,
        clear_api_key=body.clear_api_key,
        capabilities=body.capabilities,
        provider_config=body.provider_config,
    )


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(
    model_id: str,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> None:
    svc.delete(model_id)


@router.post("/{model_id}/health", response_model=ModelHealth)
def check_model_health(
    model_id: str,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> ModelHealth:
    return svc.check_health(model_id)


@router.get("/{model_id}/discover", response_model=list[str])
def discover_models(
    model_id: str,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> list[str]:
    return svc.discover_models(model_id)


@router.post("/{model_id}/pull", response_model=ModelHealth)
def pull_model(
    model_id: str,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> ModelHealth:
    return svc.pull_model(model_id)
