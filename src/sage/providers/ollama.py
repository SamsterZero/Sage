"""Ollama model provider adapter supporting external and managed runtimes."""

from __future__ import annotations

from typing import Any, cast

import httpx

from sage.core.exceptions import StorageError, ValidationError
from sage.domain.entities import ModelConfiguration
from sage.providers.base import LLMRequest, LLMResponse, ModelHealth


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

    def _client(self, timeout: float) -> httpx.Client:
        return httpx.Client(
            base_url=self._endpoint,
            timeout=timeout,
            transport=self._transport,
        )

    @staticmethod
    def _parse_json_dict(resp: httpx.Response, context: str) -> dict[str, Any]:
        try:
            data = resp.json()
        except ValueError as exc:
            raise StorageError(f"{context}: invalid JSON response from Ollama: {exc}") from exc
        if not isinstance(data, dict):
            raise StorageError(f"{context}: expected JSON object from Ollama")
        return cast(dict[str, Any], data)

    def list_models(self) -> list[str]:
        try:
            with self._client(timeout=5.0) as client:
                resp = client.get("/api/tags")
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise StorageError(f"Failed to query Ollama at {self._endpoint}: {exc}") from exc

        data = self._parse_json_dict(resp, "Failed to query Ollama")
        models = data.get("models", [])
        if not isinstance(models, list):
            raise StorageError("Failed to query Ollama: 'models' must be a list")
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
        try:
            available = self.list_models()
        except StorageError as exc:
            return ModelHealth(
                healthy=False,
                endpoint=self._endpoint,
                model_identifier=self._config.model_identifier,
                model_available=False,
                runtime_mode=self._config.runtime_mode,
                detail=str(exc),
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
            endpoint=self._endpoint,
            model_identifier=self._config.model_identifier,
            model_available=model_ok,
            runtime_mode=self._config.runtime_mode,
            detail=detail,
            available_models=available,
        )

    def pull_model(self, model_identifier: str) -> ModelHealth:
        if not model_identifier.strip():
            raise ValidationError("model_identifier cannot be empty")
        try:
            with self._client(timeout=600.0) as client:
                resp = client.post(
                    "/api/pull",
                    json={"name": model_identifier, "stream": False},
                )
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise StorageError(
                f"Failed to pull model '{model_identifier}' from {self._endpoint}: {exc}"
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

        try:
            with self._client(timeout=request.timeout_seconds) as client:
                resp = client.post("/api/chat", json=payload)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise StorageError(
                f"Ollama generation failed for '{self._config.model_identifier}': {exc}"
            ) from exc

        data = self._parse_json_dict(
            resp, f"Ollama generation failed for '{self._config.model_identifier}'"
        )
        message_raw = data.get("message")
        if not isinstance(message_raw, dict):
            raise StorageError(
                f"Ollama generation failed for '{self._config.model_identifier}': "
                "malformed 'message' object"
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
            model_identifier=str(data.get("model") or self._config.model_identifier),
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
            duration_ms=duration_ms,
            raw_metadata={"done_reason": data.get("done_reason")},
        )
