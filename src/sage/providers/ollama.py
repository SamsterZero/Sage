"""Ollama model provider adapter supporting external and managed runtimes."""

from __future__ import annotations

from typing import Any, cast

import httpx

from sage.core.exceptions import ProviderError, ValidationError
from sage.domain.entities import ModelConfiguration, ProviderCapabilities
from sage.domain.enums import ProviderErrorKind, ProviderType
from sage.providers.base import (
    LLMRequest,
    LLMResponse,
    ModelHealth,
    parse_json_dict,
    raise_for_http_error,
)

OLLAMA_DEFAULT_CAPABILITIES = ProviderCapabilities(
    text_generation=True,
    structured_json=True,
    tool_calling=True,
    streaming=True,
    embeddings=True,
    vision=False,
    model_discovery=True,
)

_THINKING_MODES = {"auto", "enabled", "disabled"}
_AUTO_DISABLE_STRUCTURED_THINKING_TAGS = ("qwen3", "deepseek-r1")


def get_configured_thinking_mode(config: ModelConfiguration) -> str:
    """Return the normalized configured thinking mode ('auto', 'enabled', 'disabled')."""
    raw = config.provider_config.get("thinking_mode")
    if isinstance(raw, str):
        normalized = raw.strip().lower()
        if normalized in _THINKING_MODES:
            return normalized
    if "think" in config.provider_config:
        return "enabled" if bool(config.provider_config["think"]) else "disabled"
    return "auto"


def resolve_ollama_thinking_mode(
    config: ModelConfiguration,
    *,
    structured_output: bool = False,
) -> tuple[str, bool | None]:
    """Resolve effective thinking mode label and Ollama `think` payload value.

    Returns:
        `(effective_mode, think_value)` where `think_value` is `True`, `False`,
        or `None` when omitted so Ollama follows the model's own defaults.
    """
    configured = get_configured_thinking_mode(config)
    if configured == "enabled":
        return "enabled", True
    if configured == "disabled":
        return "disabled", False
    if structured_output and any(
        tag in config.model_identifier.lower() for tag in _AUTO_DISABLE_STRUCTURED_THINKING_TAGS
    ):
        return "disabled", False
    return "default", None


class OllamaProvider:
    """HTTP adapter for Ollama (/api/tags, /api/chat, /api/pull)."""

    def __init__(
        self,
        config: ModelConfiguration,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._config = config
        self._endpoint = config.endpoint.rstrip("/")
        self._transport = transport
        self._http_client: httpx.Client | None = None

    def _get_client(self) -> httpx.Client:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.Client(
                base_url=self._endpoint,
                transport=self._transport,
            )
        return self._http_client

    def close(self) -> None:
        if self._http_client is not None and not self._http_client.is_closed:
            self._http_client.close()

    def capabilities(self) -> ProviderCapabilities:
        return OLLAMA_DEFAULT_CAPABILITIES

    def list_models(self) -> list[str]:
        try:
            resp = self._get_client().get("/api/tags", timeout=5.0)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(exc, f"Failed to query Ollama at {self._endpoint}") from exc

        data = parse_json_dict(resp, "Failed to query Ollama")
        models = data.get("models", [])
        if not isinstance(models, list):
            raise ProviderError(
                "Failed to query Ollama: 'models' must be a list",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        names: list[str] = []
        for item in cast(list[object], models):
            if isinstance(item, dict):
                item_dict = cast(dict[str, Any], item)
                if item_dict.get("name"):
                    names.append(str(item_dict["name"]))
        return names

    @staticmethod
    def _matches_model(target: str, available: list[str]) -> bool:
        if target in available:
            return True
        return ":" not in target and f"{target}:latest" in available

    def health_check(self) -> ModelHealth:
        caps = self.capabilities()
        try:
            available = self.list_models()
        except ProviderError as exc:
            return ModelHealth(
                healthy=False,
                provider_type=ProviderType.OLLAMA,
                endpoint=self._endpoint,
                model_identifier=self._config.model_identifier,
                model_available=False,
                runtime_mode=self._config.runtime_mode,
                detail=str(exc),
                error_kind=exc.error_kind,
                supports_discovery=True,
                capabilities=caps,
                available_models=[],
            )

        model_ok = self._matches_model(self._config.model_identifier, available)
        detail = (
            "Ollama reachable and model available"
            if model_ok
            else f"Ollama reachable, but model '{self._config.model_identifier}' is not pulled"
        )
        return ModelHealth(
            healthy=model_ok,
            provider_type=ProviderType.OLLAMA,
            endpoint=self._endpoint,
            model_identifier=self._config.model_identifier,
            model_available=model_ok,
            runtime_mode=self._config.runtime_mode,
            detail=detail,
            error_kind=None if model_ok else ProviderErrorKind.MODEL_NOT_FOUND.value,
            supports_discovery=True,
            capabilities=caps,
            available_models=available,
        )

    def pull_model(self, model_identifier: str) -> ModelHealth:
        if not model_identifier.strip():
            raise ValidationError("model_identifier cannot be empty")
        try:
            resp = self._get_client().post(
                "/api/pull",
                json={"name": model_identifier, "stream": False},
                timeout=600.0,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(
                exc, f"Failed to pull model '{model_identifier}' from {self._endpoint}"
            ) from exc
        return self.health_check()

    def generate(self, request: LLMRequest) -> LLMResponse:
        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        for msg in request.messages:
            messages.append({"role": msg.role, "content": msg.content})

        options: dict[str, Any] = dict(self._config.generation_params)
        options["num_ctx"] = self._config.context_window
        if request.temperature is not None:
            options["temperature"] = request.temperature
        if request.max_tokens is not None:
            options["num_predict"] = request.max_tokens

        payload: dict[str, Any] = {
            "model": self._config.model_identifier,
            "messages": messages,
            "stream": False,
            "options": options,
        }
        if request.json_schema is not None:
            payload["format"] = request.json_schema
        elif request.force_json:
            payload["format"] = "json"

        structured_output = request.json_schema is not None or request.force_json
        effective_thinking_mode, think_value = resolve_ollama_thinking_mode(
            self._config,
            structured_output=structured_output,
        )
        if think_value is not None:
            payload["think"] = think_value

        try:
            resp = self._get_client().post(
                "/api/chat",
                json=payload,
                timeout=request.timeout_seconds,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise raise_for_http_error(
                exc, f"Ollama generation failed for '{self._config.model_identifier}'"
            ) from exc

        data = parse_json_dict(
            resp, f"Ollama generation failed for '{self._config.model_identifier}'"
        )
        message_raw = data.get("message")
        if not isinstance(message_raw, dict):
            raise ProviderError(
                f"Ollama generation failed for '{self._config.model_identifier}': "
                "malformed 'message' object",
                error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
                retryable=True,
            )
        message = cast(dict[str, Any], message_raw)
        content = str(message.get("content", ""))
        total_duration_ns = data.get("total_duration")
        duration_ms = (
            int(total_duration_ns // 1_000_000)
            if isinstance(total_duration_ns, (int, float))
            else None
        )
        return LLMResponse(
            content=content,
            model_identifier=str(data.get("model", self._config.model_identifier)),
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
            duration_ms=duration_ms,
            raw_metadata={
                "done_reason": data.get("done_reason"),
                "provider_type": ProviderType.OLLAMA.value,
                "thinking_mode": effective_thinking_mode,
            },
        )
