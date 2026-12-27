"""Anthropic Messages API provider adapter."""

from __future__ import annotations

import time
from typing import Any, cast

import httpx

from sage.core.exceptions import ProviderError
from sage.domain.entities import ModelConfiguration, ProviderCapabilities
from sage.domain.enums import ProviderErrorKind, ProviderType
from sage.providers.base import (
    LLMRequest,
    LLMResponse,
    ModelHealth,
    parse_json_dict,
    raise_for_http_error,
)

ANTHROPIC_DEFAULT_CAPABILITIES = ProviderCapabilities(
    text_generation=True,
    structured_json=False,
    tool_calling=True,
    streaming=True,
    embeddings=False,
    vision=True,
    model_discovery=True,
)


class AnthropicProvider:
    """HTTP adapter for Anthropic (/v1/models, /v1/messages)."""

    def __init__(
        self,
        config: ModelConfiguration,
        *,
        api_key: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._config = config
        self._endpoint = config.endpoint.rstrip("/")
        self._api_key = api_key
        self._transport = transport

    def capabilities(self) -> ProviderCapabilities:
        if self._config.capabilities.model_fields_set:
            return self._config.capabilities
        return ANTHROPIC_DEFAULT_CAPABILITIES

    def _headers(self) -> dict[str, str]:
        version = str(self._config.provider_config.get("anthropic_version", "2023-06-01"))
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": version,
        }
        if self._api_key:
            headers["x-api-key"] = self._api_key
        return headers

    def _client(self, timeout: float) -> httpx.Client:
        return httpx.Client(
            base_url=self._endpoint,
            headers=self._headers(),
            timeout=timeout,
            transport=self._transport,
        )

    def list_models(self) -> list[str]:
        if not self._api_key:
            raise ProviderError(
                "Anthropic API key is not configured",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                retryable=False,
            )
        try:
            with self._client(timeout=8.0) as client:
                resp = client.get("/v1/models")
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(
                exc, f"Failed to query Anthropic at {self._endpoint}"
            ) from exc

        data = parse_json_dict(resp, "Failed to query Anthropic")
        models_raw = data.get("data", [])
        if not isinstance(models_raw, list):
            raise ProviderError(
                "Failed to query Anthropic: 'data' must be a list",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        names: list[str] = []
        for item in cast(list[object], models_raw):
            if isinstance(item, dict):
                item_dict = cast(dict[str, Any], item)
                if item_dict.get("id"):
                    names.append(str(item_dict["id"]))
        return names

    def health_check(self) -> ModelHealth:
        caps = self.capabilities()
        if not self._api_key:
            return ModelHealth(
                healthy=False,
                provider_type=ProviderType.ANTHROPIC,
                endpoint=self._endpoint,
                model_identifier=self._config.model_identifier,
                model_available=False,
                runtime_mode=self._config.runtime_mode,
                detail="Anthropic API key is not configured",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                supports_discovery=caps.model_discovery,
                capabilities=caps,
                available_models=[],
            )
        try:
            available = self.list_models()
        except ProviderError as exc:
            return ModelHealth(
                healthy=False,
                provider_type=ProviderType.ANTHROPIC,
                endpoint=self._endpoint,
                model_identifier=self._config.model_identifier,
                model_available=False,
                runtime_mode=self._config.runtime_mode,
                detail=str(exc),
                error_kind=exc.error_kind,
                supports_discovery=caps.model_discovery,
                capabilities=caps,
                available_models=[],
            )

        model_ok = self._config.model_identifier in available if available else True
        detail = (
            "Anthropic reachable and model available"
            if model_ok
            else f"Anthropic reachable, but model '{self._config.model_identifier}' was not found"
        )
        return ModelHealth(
            healthy=model_ok,
            provider_type=ProviderType.ANTHROPIC,
            endpoint=self._endpoint,
            model_identifier=self._config.model_identifier,
            model_available=model_ok,
            runtime_mode=self._config.runtime_mode,
            detail=detail,
            error_kind=None if model_ok else ProviderErrorKind.MODEL_NOT_FOUND.value,
            supports_discovery=caps.model_discovery,
            capabilities=caps,
            available_models=available,
        )

    def pull_model(self, model_identifier: str) -> ModelHealth:
        raise ProviderError(
            "Anthropic does not support remote model pulls",
            error_kind=ProviderErrorKind.UNSUPPORTED_CAPABILITY.value,
            retryable=False,
        )

    def generate(self, request: LLMRequest) -> LLMResponse:
        if not self._api_key:
            raise ProviderError(
                "Anthropic API key is not configured",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                retryable=False,
            )

        messages: list[dict[str, str]] = [
            {
                "role": "assistant" if msg.role == "assistant" else "user",
                "content": msg.content,
            }
            for msg in request.messages
        ]

        payload: dict[str, Any] = {
            "model": self._config.model_identifier,
            "messages": messages,
            "max_tokens": request.max_tokens or 4096,
        }
        if request.system_prompt:
            payload["system"] = request.system_prompt
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        elif "temperature" in self._config.generation_params:
            payload["temperature"] = self._config.generation_params["temperature"]

        t0 = time.monotonic()
        try:
            with self._client(timeout=request.timeout_seconds) as client:
                resp = client.post("/v1/messages", json=payload)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(
                exc, f"Anthropic generation failed for '{self._config.model_identifier}'"
            ) from exc
        duration_ms = int((time.monotonic() - t0) * 1000)

        data = parse_json_dict(
            resp, f"Anthropic generation failed for '{self._config.model_identifier}'"
        )
        blocks = data.get("content")
        if not isinstance(blocks, list) or not blocks:
            raise ProviderError(
                "Anthropic response missing 'content' blocks",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        text_parts: list[str] = []
        for block in cast(list[object], blocks):
            if isinstance(block, dict):
                block_dict = cast(dict[str, Any], block)
                if block_dict.get("type") == "text" and "text" in block_dict:
                    text_parts.append(str(block_dict["text"]))
        usage_raw = data.get("usage")
        usage = cast(dict[str, Any], usage_raw) if isinstance(usage_raw, dict) else {}
        return LLMResponse(
            content="".join(text_parts),
            model_identifier=str(data.get("model", self._config.model_identifier)),
            prompt_tokens=usage.get("input_tokens"),
            completion_tokens=usage.get("output_tokens"),
            duration_ms=duration_ms,
            raw_metadata={
                "stop_reason": data.get("stop_reason"),
                "provider_type": ProviderType.ANTHROPIC.value,
            },
        )
