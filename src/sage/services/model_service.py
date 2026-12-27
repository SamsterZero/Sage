"""Service for managing model configurations and runtime health checks."""

from __future__ import annotations

from typing import Any

import httpx

from sage.core.exceptions import NotFoundError, ValidationError
from sage.core.security import new_id, utc_now_iso
from sage.domain.entities import ModelConfiguration
from sage.domain.enums import ProviderType, RuntimeMode
from sage.providers.base import ModelHealth
from sage.providers.registry import create_provider
from sage.storage.repositories import ModelConfigRepository


class ModelService:
    def __init__(
        self,
        repo: ModelConfigRepository,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._repo = repo
        self._transport = transport

    def list_all(self) -> list[ModelConfiguration]:
        return self._repo.list_all()

    def get(self, model_id: str) -> ModelConfiguration:
        cfg = self._repo.get(model_id)
        if cfg is None:
            raise NotFoundError(f"ModelConfiguration not found: {model_id}")
        return cfg

    def get_default(self) -> ModelConfiguration:
        cfg = self._repo.get_default()
        if cfg is None:
            raise NotFoundError("No default ModelConfiguration configured")
        return cfg

    def create(
        self,
        name: str,
        provider_type: ProviderType,
        runtime_mode: RuntimeMode,
        endpoint: str,
        model_identifier: str,
        context_window: int = 8192,
        generation_params: dict[str, Any] | None = None,
        is_default: bool = False,
    ) -> ModelConfiguration:
        if context_window <= 0:
            raise ValidationError("context_window must be positive")
        ts = utc_now_iso()
        cfg = ModelConfiguration(
            id=new_id(),
            name=name.strip(),
            provider_type=provider_type,
            runtime_mode=runtime_mode,
            endpoint=endpoint.strip().rstrip("/"),
            model_identifier=model_identifier.strip(),
            context_window=context_window,
            generation_params=generation_params or {},
            is_default=is_default,
            created_at=ts,
            updated_at=ts,
        )
        return self._repo.create(cfg)

    def update(
        self,
        model_id: str,
        name: str | None = None,
        provider_type: ProviderType | None = None,
        runtime_mode: RuntimeMode | None = None,
        endpoint: str | None = None,
        model_identifier: str | None = None,
        context_window: int | None = None,
        generation_params: dict[str, Any] | None = None,
        is_default: bool | None = None,
    ) -> ModelConfiguration:
        existing = self.get(model_id)
        if context_window is not None and context_window <= 0:
            raise ValidationError("context_window must be positive")
        updated = existing.model_copy(
            update={
                "name": name.strip() if name is not None else existing.name,
                "provider_type": provider_type
                if provider_type is not None
                else existing.provider_type,
                "runtime_mode": runtime_mode if runtime_mode is not None else existing.runtime_mode,
                "endpoint": endpoint.strip().rstrip("/")
                if endpoint is not None
                else existing.endpoint,
                "model_identifier": model_identifier.strip()
                if model_identifier is not None
                else existing.model_identifier,
                "context_window": context_window
                if context_window is not None
                else existing.context_window,
                "generation_params": generation_params
                if generation_params is not None
                else existing.generation_params,
                "is_default": is_default if is_default is not None else existing.is_default,
                "updated_at": utc_now_iso(),
            }
        )
        return self._repo.update(updated)

    def delete(self, model_id: str) -> None:
        if not self._repo.delete(model_id):
            raise NotFoundError(f"ModelConfiguration not found: {model_id}")

    def check_health(self, model_id: str) -> ModelHealth:
        cfg = self.get(model_id)
        provider = create_provider(cfg, transport=self._transport)
        return provider.health_check()

    def pull_model(self, model_id: str) -> ModelHealth:
        cfg = self.get(model_id)
        provider = create_provider(cfg, transport=self._transport)
        return provider.pull_model(cfg.model_identifier)
