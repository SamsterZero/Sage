"""Model configuration and runtime health REST endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from sage.api.deps import get_model_service, verify_api_key
from sage.domain.entities import ModelConfiguration
from sage.domain.enums import ProviderType, RuntimeMode
from sage.providers.base import ModelHealth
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
    endpoint: str = Field(min_length=1)
    model_identifier: str = Field(min_length=1)
    context_window: int = Field(default=8192, gt=0)
    generation_params: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False


class ModelConfigUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    provider_type: ProviderType | None = None
    runtime_mode: RuntimeMode | None = None
    endpoint: str | None = Field(default=None, min_length=1)
    model_identifier: str | None = Field(default=None, min_length=1)
    context_window: int | None = Field(default=None, gt=0)
    generation_params: dict[str, Any] | None = None
    is_default: bool | None = None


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


@router.post("/{model_id}/pull", response_model=ModelHealth)
def pull_model(
    model_id: str,
    svc: Annotated[ModelService, Depends(get_model_service)],
) -> ModelHealth:
    return svc.pull_model(model_id)
