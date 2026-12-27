"""OpenAI-compatible provider adapter (OpenAI, LM Studio, vLLM, llama.cpp, generic)."""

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

_DEFAULT_CAPS_BY_TYPE: dict[ProviderType, ProviderCapabilities] = {
    ProviderType.OPENAI: ProviderCapabilities(
        text_generation=True,
        structured_json=True,
        tool_calling=True,
        streaming=True,
        embeddings=True,
        vision=True,
        model_discovery=True,
    ),
    ProviderType.LMSTUDIO: ProviderCapabilities(
        text_generation=True,
        structured_json=True,
        tool_calling=True,
        streaming=True,
        embeddings=True,
        vision=False,
        model_discovery=True,
    ),
    ProviderType.VLLM: ProviderCapabilities(
        text_generation=True,
        structured_json=True,
        tool_calling=True,
        streaming=True,
        embeddings=True,
        vision=False,
        model_discovery=True,
    ),
    ProviderType.LLAMACPP: ProviderCapabilities(
        text_generation=True,
        structured_json=True,
        tool_calling=False,
        streaming=True,
        embeddings=True,
        vision=False,
        model_discovery=True,
    ),
    ProviderType.OPENAI_COMPATIBLE: ProviderCapabilities(
        text_generation=True,
        structured_json=True,
        tool_calling=False,
        streaming=True,
        embeddings=False,
        vision=False,
        model_discovery=True,
    ),
}


class OpenAICompatibleProvider:
    """HTTP adapter for OpenAI-compatible /v1/models and /v1/chat/completions APIs."""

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
        default_caps = _DEFAULT_CAPS_BY_TYPE.get(
            self._config.provider_type,
            _DEFAULT_CAPS_BY_TYPE[ProviderType.OPENAI_COMPATIBLE],
        )
        # Honor explicit overrides stored on the configuration when present.
        if self._config.capabilities.model_fields_set:
            return self._config.capabilities
        return default_caps

    def _v1_url(self, suffix: str) -> str:
        if self._endpoint.endswith("/v1"):
            return suffix
        return f"/v1{suffix}"

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _client(self, timeout: float) -> httpx.Client:
        return httpx.Client(
            base_url=self._endpoint,
            headers=self._headers(),
            timeout=timeout,
            transport=self._transport,
        )

    def list_models(self) -> list[str]:
        try:
            with self._client(timeout=8.0) as client:
                resp = client.get(self._v1_url("/models"))
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(
                exc, f"Failed to query {self._config.provider_type.value} at {self._endpoint}"
            ) from exc

        data = parse_json_dict(resp, f"Failed to query {self._config.provider_type.value}")
        models_raw = data.get("data", [])
        if not isinstance(models_raw, list):
            raise ProviderError(
                f"Failed to query {self._config.provider_type.value}: 'data' must be a list",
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
        if self._config.provider_type == ProviderType.OPENAI and not self._api_key:
            return ModelHealth(
                healthy=False,
                provider_type=self._config.provider_type,
                endpoint=self._endpoint,
                model_identifier=self._config.model_identifier,
                model_available=False,
                runtime_mode=self._config.runtime_mode,
                detail="OpenAI API key is not configured",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                supports_discovery=caps.model_discovery,
                capabilities=caps,
                available_models=[],
            )

        try:
            available = self.list_models()
        except ProviderError as exc:
            # Some generic OpenAI-compatible endpoints disable /v1/models (404).
            if (
                exc.error_kind == ProviderErrorKind.MODEL_NOT_FOUND.value
                and not caps.model_discovery
            ):
                return ModelHealth(
                    healthy=True,
                    provider_type=self._config.provider_type,
                    endpoint=self._endpoint,
                    model_identifier=self._config.model_identifier,
                    model_available=True,
                    runtime_mode=self._config.runtime_mode,
                    detail="Endpoint reachable (model discovery disabled; using manual model ID)",
                    supports_discovery=False,
                    capabilities=caps,
                    available_models=[],
                )
            return ModelHealth(
                healthy=False,
                provider_type=self._config.provider_type,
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
            f"{self._config.provider_type.value} reachable and model available"
            if model_ok
            else f"{self._config.provider_type.value} reachable, but model "
            f"'{self._config.model_identifier}' was not found in /v1/models"
        )
        return ModelHealth(
            healthy=model_ok,
            provider_type=self._config.provider_type,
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
            f"Provider '{self._config.provider_type.value}' does not support remote model pulls",
            error_kind=ProviderErrorKind.UNSUPPORTED_CAPABILITY.value,
            retryable=False,
        )

    def generate(self, request: LLMRequest) -> LLMResponse:
        if self._config.provider_type == ProviderType.OPENAI and not self._api_key:
            raise ProviderError(
                "OpenAI API key is not configured",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                retryable=False,
            )

        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        for msg in request.messages:
            messages.append({"role": msg.role, "content": msg.content})

        payload: dict[str, Any] = {
            "model": self._config.model_identifier,
            "messages": messages,
            "stream": False,
        }
        for key, value in self._config.generation_params.items():
            if key not in {"num_ctx", "num_predict"}:
                payload[key] = value
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        caps = self.capabilities()
        if caps.structured_json:
            if request.json_schema is not None and self._config.provider_type in {
                ProviderType.OPENAI,
                ProviderType.LMSTUDIO,
                ProviderType.VLLM,
                ProviderType.LLAMACPP,
            }:
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "sage_output",
                        "strict": False,
                        "schema": request.json_schema,
                    },
                }
            elif request.force_json or request.json_schema is not None:
                payload["response_format"] = {"type": "json_object"}

        t0 = time.monotonic()
        try:
            with self._client(timeout=request.timeout_seconds) as client:
                resp = client.post(self._v1_url("/chat/completions"), json=payload)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(
                exc,
                f"{self._config.provider_type.value} generation failed for "
                f"'{self._config.model_identifier}'",
            ) from exc
        duration_ms = int((time.monotonic() - t0) * 1000)

        data = parse_json_dict(
            resp,
            f"{self._config.provider_type.value} generation failed for "
            f"'{self._config.model_identifier}'",
        )
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderError(
                f"{self._config.provider_type.value} response missing 'choices'",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        first = cast(list[object], choices)[0]
        if not isinstance(first, dict):
            raise ProviderError(
                f"{self._config.provider_type.value} response malformed choice",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        first_dict = cast(dict[str, Any], first)
        message_raw = first_dict.get("message")
        if not isinstance(message_raw, dict):
            raise ProviderError(
                f"{self._config.provider_type.value} response missing 'message'",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        message = cast(dict[str, Any], message_raw)
        content = str(message.get("content", ""))

        usage_raw = data.get("usage")
        usage = cast(dict[str, Any], usage_raw) if isinstance(usage_raw, dict) else {}
        return LLMResponse(
            content=content,
            model_identifier=str(data.get("model", self._config.model_identifier)),
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            duration_ms=duration_ms,
            raw_metadata={
                "finish_reason": first_dict.get("finish_reason"),
                "provider_type": self._config.provider_type.value,
            },
        )
