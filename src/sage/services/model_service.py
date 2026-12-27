"""Service for managing model configurations and runtime health checks."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import httpx

from sage.core.exceptions import NotFoundError, ValidationError
from sage.core.security import new_id, utc_now_iso
from sage.domain.entities import ModelConfiguration
from sage.domain.enums import ProviderType, RuntimeMode
from sage.providers.base import ModelHealth
from sage.providers.registry import create_provider
from sage.storage.repositories import ModelConfigRepository

_DEFAULT_ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "ollama"})


def _require_non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"{field_name} cannot be empty")
    return cleaned


def _validate_endpoint(endpoint: str, allowed_hosts: set[str] | frozenset[str] | None) -> str:
    cleaned = endpoint.strip().rstrip("/")
    parsed = urlsplit(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValidationError("endpoint must be an absolute HTTP or HTTPS URL")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValidationError(f"endpoint has an invalid port: {exc}") from exc
    if port is not None and not (1 <= port <= 65535):
        raise ValidationError("endpoint port must be between 1 and 65535")

    host = parsed.hostname
    if not host:
        raise ValidationError("endpoint must include a valid host")
    if parsed.username or parsed.password:
        raise ValidationError("endpoint must not embed credentials")

    hosts = _DEFAULT_ALLOWED_HOSTS if allowed_hosts is None else allowed_hosts
    if "*" not in hosts and host.lower() not in {h.lower() for h in hosts}:
        raise ValidationError(f"endpoint host '{host}' is not in allowed_model_hosts")
    return cleaned


class ModelService:
    def __init__(
        self,
        repo: ModelConfigRepository,
        transport: httpx.BaseTransport | None = None,
        allowed_hosts: set[str] | None = None,
    ) -> None:
        self._repo = repo
        self._transport = transport
        self._allowed_hosts = allowed_hosts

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
            name=_require_non_empty(name, "name"),
            provider_type=provider_type,
            runtime_mode=runtime_mode,
            endpoint=_validate_endpoint(endpoint, self._allowed_hosts),
            model_identifier=_require_non_empty(model_identifier, "model_identifier"),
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
        updates: dict[str, Any] = {"updated_at": utc_now_iso()}
        if name is not None:
            updates["name"] = _require_non_empty(name, "name")
        if provider_type is not None:
            updates["provider_type"] = provider_type
        if runtime_mode is not None:
            updates["runtime_mode"] = runtime_mode
        if endpoint is not None:
            updates["endpoint"] = _validate_endpoint(endpoint, self._allowed_hosts)
        if model_identifier is not None:
            updates["model_identifier"] = _require_non_empty(model_identifier, "model_identifier")
        if context_window is not None:
            if context_window <= 0:
                raise ValidationError("context_window must be positive")
            updates["context_window"] = context_window
        if generation_params is not None:
            updates["generation_params"] = generation_params
        if is_default is not None:
            updates["is_default"] = is_default

        return self._repo.patch(model_id, updates)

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
