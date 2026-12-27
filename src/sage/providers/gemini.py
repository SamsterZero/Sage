"""Google Gemini REST API provider adapter."""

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

GEMINI_DEFAULT_CAPABILITIES = ProviderCapabilities(
    text_generation=True,
    structured_json=True,
    tool_calling=True,
    streaming=True,
    embeddings=True,
    vision=True,
    model_discovery=True,
)


class GeminiProvider:
    """HTTP adapter for Google Gemini Generative Language API (/v1beta/models)."""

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
        return GEMINI_DEFAULT_CAPABILITIES

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["x-goog-api-key"] = self._api_key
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
                "Google Gemini API key is not configured",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                retryable=False,
            )
        try:
            with self._client(timeout=8.0) as client:
                resp = client.get("/v1beta/models")
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(exc, f"Failed to query Gemini at {self._endpoint}") from exc

        data = parse_json_dict(resp, "Failed to query Gemini")
        models_raw = data.get("models", [])
        if not isinstance(models_raw, list):
            raise ProviderError(
                "Failed to query Gemini: 'models' must be a list",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        names: list[str] = []
        for item in cast(list[object], models_raw):
            if isinstance(item, dict):
                item_dict = cast(dict[str, Any], item)
                methods = item_dict.get("supportedGenerationMethods")
                if isinstance(methods, list) and "generateContent" not in methods:
                    continue
                raw_name = str(item_dict.get("name", ""))
                if raw_name:
                    names.append(raw_name.removeprefix("models/"))
        return names

    def health_check(self) -> ModelHealth:
        caps = self.capabilities()
        if not self._api_key:
            return ModelHealth(
                healthy=False,
                provider_type=ProviderType.GEMINI,
                endpoint=self._endpoint,
                model_identifier=self._config.model_identifier,
                model_available=False,
                runtime_mode=self._config.runtime_mode,
                detail="Google Gemini API key is not configured",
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
                provider_type=ProviderType.GEMINI,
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

        target = self._config.model_identifier.removeprefix("models/")
        model_ok = target in available if available else True
        detail = (
            "Gemini reachable and model available"
            if model_ok
            else f"Gemini reachable, but model '{self._config.model_identifier}' was not found"
        )
        return ModelHealth(
            healthy=model_ok,
            provider_type=ProviderType.GEMINI,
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
            "Google Gemini does not support remote model pulls",
            error_kind=ProviderErrorKind.UNSUPPORTED_CAPABILITY.value,
            retryable=False,
        )

    def generate(self, request: LLMRequest) -> LLMResponse:
        if not self._api_key:
            raise ProviderError(
                "Google Gemini API key is not configured",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                retryable=False,
            )

        model_id = self._config.model_identifier.removeprefix("models/")
        contents = [
            {
                "role": "model" if msg.role == "assistant" else "user",
                "parts": [{"text": msg.content}],
            }
            for msg in request.messages
        ]

        generation_config: dict[str, Any] = {}
        if request.temperature is not None:
            generation_config["temperature"] = request.temperature
        elif "temperature" in self._config.generation_params:
            generation_config["temperature"] = self._config.generation_params["temperature"]
        if request.max_tokens is not None:
            generation_config["maxOutputTokens"] = request.max_tokens
        if request.force_json or request.json_schema is not None:
            generation_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {"contents": contents}
        if request.system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": request.system_prompt}]}
        if generation_config:
            payload["generationConfig"] = generation_config

        t0 = time.monotonic()
        try:
            with self._client(timeout=request.timeout_seconds) as client:
                resp = client.post(f"/v1beta/models/{model_id}:generateContent", json=payload)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(
                exc, f"Gemini generation failed for '{self._config.model_identifier}'"
            ) from exc
        duration_ms = int((time.monotonic() - t0) * 1000)

        data = parse_json_dict(
            resp, f"Gemini generation failed for '{self._config.model_identifier}'"
        )
        candidates = data.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ProviderError(
                "Gemini response missing 'candidates'",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        first = cast(list[object], candidates)[0]
        if not isinstance(first, dict):
            raise ProviderError(
                "Gemini response malformed candidate",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        first_dict = cast(dict[str, Any], first)
        content_raw = first_dict.get("content")
        if not isinstance(content_raw, dict):
            raise ProviderError(
                "Gemini response missing candidate 'content'",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        parts_raw = cast(dict[str, Any], content_raw).get("parts", [])
        text_parts: list[str] = []
        if isinstance(parts_raw, list):
            for part in cast(list[object], parts_raw):
                if isinstance(part, dict):
                    part_dict = cast(dict[str, Any], part)
                    if "text" in part_dict:
                        text_parts.append(str(part_dict["text"]))
        usage_raw = data.get("usageMetadata")
        usage = cast(dict[str, Any], usage_raw) if isinstance(usage_raw, dict) else {}
        return LLMResponse(
            content="".join(text_parts),
            model_identifier=self._config.model_identifier,
            prompt_tokens=usage.get("promptTokenCount"),
            completion_tokens=usage.get("candidatesTokenCount"),
            duration_ms=duration_ms,
            raw_metadata={
                "finish_reason": first_dict.get("finishReason"),
                "provider_type": ProviderType.GEMINI.value,
            },
        )
