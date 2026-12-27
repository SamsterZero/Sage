"""Service for managing multi-provider model configurations, health, and agent assignments."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import httpx

from sage.core.exceptions import NotFoundError, ValidationError
from sage.core.security import SecretResolver, new_id, utc_now_iso
from sage.domain.entities import (
    AgentModelAssignment,
    ModelConfiguration,
    ProviderCapabilities,
)
from sage.domain.enums import AgentName, ProviderType, RuntimeMode
from sage.providers.base import ModelHealth, ProviderDescriptor
from sage.providers.registry import (
    CLOUD_PROVIDER_DEFAULT_HOSTS,
    PROVIDER_DESCRIPTORS,
    create_provider,
    default_capabilities_for,
    list_provider_descriptors,
)
from sage.storage.repositories import AgentModelAssignmentRepository, ModelConfigRepository

_DEFAULT_ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "ollama"})


def _require_non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"{field_name} cannot be empty")
    return cleaned


def _validate_endpoint(
    endpoint: str,
    provider_type: ProviderType,
    allowed_hosts: set[str] | frozenset[str] | None,
) -> str:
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

    base_hosts = _DEFAULT_ALLOWED_HOSTS if allowed_hosts is None else allowed_hosts
    provider_hosts = CLOUD_PROVIDER_DEFAULT_HOSTS.get(provider_type, frozenset())
    effective_hosts = {h.lower() for h in base_hosts} | {h.lower() for h in provider_hosts}

    if "*" not in effective_hosts and host.lower() not in effective_hosts:
        raise ValidationError(f"endpoint host '{host}' is not in allowed_model_hosts")
    return cleaned


class ModelService:
    def __init__(
        self,
        repo: ModelConfigRepository,
        transport: httpx.BaseTransport | None = None,
        allowed_hosts: set[str] | None = None,
        secret_resolver: SecretResolver | None = None,
        assignments_repo: AgentModelAssignmentRepository | None = None,
    ) -> None:
        self._repo = repo
        self._transport = transport
        self._allowed_hosts = allowed_hosts
        self._secrets = secret_resolver or SecretResolver()
        self._assignments = assignments_repo

    def list_providers(self) -> list[ProviderDescriptor]:
        return list_provider_descriptors()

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
        endpoint: str | None,
        model_identifier: str,
        context_window: int = 8192,
        generation_params: dict[str, Any] | None = None,
        is_default: bool = False,
        api_key: str | None = None,
        secret_ref: str | None = None,
        capabilities: ProviderCapabilities | None = None,
        provider_config: dict[str, Any] | None = None,
    ) -> ModelConfiguration:
        if context_window <= 0:
            raise ValidationError("context_window must be positive")
        model_id = new_id()
        ts = utc_now_iso()
        raw_endpoint = (
            endpoint.strip()
            if endpoint and endpoint.strip()
            else PROVIDER_DESCRIPTORS[provider_type].default_endpoint
        )
        validated_endpoint = _validate_endpoint(raw_endpoint, provider_type, self._allowed_hosts)

        resolved_secret_ref = secret_ref.strip() if secret_ref and secret_ref.strip() else None
        if resolved_secret_ref and resolved_secret_ref.startswith("sage_integration_"):
            raise ValidationError("ModelConfiguration cannot use an integration secret_ref")
        if api_key is not None and api_key.strip():
            resolved_secret_ref = resolved_secret_ref or f"sage_model_{model_id}"
            self._secrets.set_local_secret(resolved_secret_ref, api_key.strip())

        cfg = ModelConfiguration(
            id=model_id,
            name=_require_non_empty(name, "name"),
            provider_type=provider_type,
            runtime_mode=runtime_mode,
            endpoint=validated_endpoint,
            model_identifier=_require_non_empty(model_identifier, "model_identifier"),
            context_window=context_window,
            generation_params=generation_params or {},
            secret_ref=resolved_secret_ref,
            has_api_key=bool(resolved_secret_ref),
            capabilities=capabilities or default_capabilities_for(provider_type),
            provider_config=provider_config or {},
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
        api_key: str | None = None,
        secret_ref: str | None = None,
        clear_api_key: bool = False,
        capabilities: ProviderCapabilities | None = None,
        provider_config: dict[str, Any] | None = None,
    ) -> ModelConfiguration:
        existing = self.get(model_id)
        effective_provider = provider_type or existing.provider_type

        updates: dict[str, Any] = {"updated_at": utc_now_iso()}
        if name is not None:
            updates["name"] = _require_non_empty(name, "name")
        if provider_type is not None:
            updates["provider_type"] = provider_type
        if runtime_mode is not None:
            updates["runtime_mode"] = runtime_mode
        if endpoint is not None:
            updates["endpoint"] = _validate_endpoint(
                endpoint, effective_provider, self._allowed_hosts
            )
        if model_identifier is not None:
            updates["model_identifier"] = _require_non_empty(model_identifier, "model_identifier")
        if context_window is not None:
            if context_window <= 0:
                raise ValidationError("context_window must be positive")
            updates["context_window"] = context_window
        if generation_params is not None:
            updates["generation_params"] = generation_params
        if capabilities is not None:
            updates["capabilities"] = capabilities
        if provider_config is not None:
            updates["provider_config"] = provider_config
        if is_default is not None:
            updates["is_default"] = is_default

        if clear_api_key:
            if existing.secret_ref and not existing.secret_ref.startswith("sage_integration_"):
                self._secrets.delete_local_secret(existing.secret_ref)
            updates["secret_ref"] = None
            updates["has_api_key"] = False
        elif api_key is not None and api_key.strip():
            target_ref = (
                secret_ref.strip()
                if secret_ref and secret_ref.strip()
                else existing.secret_ref or f"sage_model_{model_id}"
            )
            if target_ref.startswith("sage_integration_"):
                raise ValidationError("ModelConfiguration cannot use an integration secret_ref")
            self._secrets.set_local_secret(target_ref, api_key.strip())
            updates["secret_ref"] = target_ref
            updates["has_api_key"] = True
        elif secret_ref is not None:
            cleaned_ref = secret_ref.strip() or None
            if cleaned_ref and cleaned_ref.startswith("sage_integration_"):
                raise ValidationError("ModelConfiguration cannot use an integration secret_ref")
            updates["secret_ref"] = cleaned_ref
            updates["has_api_key"] = bool(cleaned_ref)

        return self._repo.patch(model_id, updates)

    def delete(self, model_id: str) -> None:
        existing = self.get(model_id)
        if existing.secret_ref and not existing.secret_ref.startswith("sage_integration_"):
            self._secrets.delete_local_secret(existing.secret_ref)
        if not self._repo.delete(model_id):
            raise NotFoundError(f"ModelConfiguration not found: {model_id}")

    def check_health(self, model_id: str) -> ModelHealth:
        cfg = self.get(model_id)
        provider = create_provider(cfg, transport=self._transport, secret_resolver=self._secrets)
        return provider.health_check()

    def discover_models(self, model_id: str) -> list[str]:
        cfg = self.get(model_id)
        provider = create_provider(cfg, transport=self._transport, secret_resolver=self._secrets)
        return provider.list_models()

    def pull_model(self, model_id: str) -> ModelHealth:
        cfg = self.get(model_id)
        provider = create_provider(cfg, transport=self._transport, secret_resolver=self._secrets)
        return provider.pull_model(cfg.model_identifier)

    def list_agent_assignments(self) -> list[AgentModelAssignment]:
        if self._assignments is None:
            return []
        return self._assignments.list_all()

    def set_agent_assignment(
        self, agent_name: AgentName, model_config_id: str
    ) -> AgentModelAssignment:
        if self._assignments is None:
            raise ValidationError("Agent model assignment repository is not configured")
        self.get(model_config_id)
        return self._assignments.upsert(
            AgentModelAssignment(
                agent_name=agent_name,
                model_config_id=model_config_id,
                updated_at=utc_now_iso(),
            )
        )

    def clear_agent_assignment(self, agent_name: AgentName) -> None:
        if self._assignments is None:
            return
        self._assignments.delete(agent_name)
