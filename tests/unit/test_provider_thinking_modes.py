"""Independent tests for provider thinking-mode support and execution metadata."""

from __future__ import annotations

import json
from typing import Any

import httpx

from sage.domain.entities import ModelConfiguration
from sage.domain.enums import ProviderType, RuntimeMode
from sage.providers.anthropic import AnthropicProvider
from sage.providers.base import LLMMessage, LLMRequest
from sage.providers.gemini import GeminiProvider
from sage.providers.ollama import OllamaProvider
from sage.providers.openai_compatible import OpenAICompatibleProvider


def _cfg(provider_type: ProviderType, endpoint: str, model_id: str) -> ModelConfiguration:
    ts = "2026-01-01T00:00:00+00:00"
    return ModelConfiguration(
        id="m-1",
        name=f"{provider_type.value}-test",
        provider_type=provider_type,
        runtime_mode=RuntimeMode.EXTERNAL,
        endpoint=endpoint,
        model_identifier=model_id,
        context_window=8192,
        provider_config={"thinking_mode": "disabled"},
        created_at=ts,
        updated_at=ts,
    )


def test_ollama_applies_thinking_mode_while_other_providers_ignore_it() -> None:
    req = LLMRequest(messages=[LLMMessage(role="user", content="hello")], force_json=True)

    captured_ollama: dict[str, Any] = {}

    def ollama_handler(request: httpx.Request) -> httpx.Response:
        captured_ollama.update(json.loads(request.content))
        return httpx.Response(200, json={"model": "qwen3:4b", "message": {"content": "{}"}})

    ollama = OllamaProvider(
        _cfg(ProviderType.OLLAMA, "http://localhost:11434", "qwen3:4b"),
        transport=httpx.MockTransport(ollama_handler),
    )
    ollama_resp = ollama.generate(req)
    assert captured_ollama["think"] is False
    assert ollama_resp.raw_metadata["thinking_mode"] == "disabled"

    captured_openai: dict[str, Any] = {}

    def openai_handler(request: httpx.Request) -> httpx.Response:
        captured_openai.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"model": "gpt-4o-mini", "choices": [{"message": {"content": "{}"}}]},
        )

    openai = OpenAICompatibleProvider(
        _cfg(ProviderType.OPENAI, "https://api.openai.com", "gpt-4o-mini"),
        api_key="sk-test",
        transport=httpx.MockTransport(openai_handler),
    )
    openai.generate(req)
    assert "think" not in captured_openai
    assert "thinking_mode" not in captured_openai

    captured_anthropic: dict[str, Any] = {}

    def anthropic_handler(request: httpx.Request) -> httpx.Response:
        captured_anthropic.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"model": "claude-3-7-sonnet", "content": [{"type": "text", "text": "{}"}]},
        )

    anthropic = AnthropicProvider(
        _cfg(ProviderType.ANTHROPIC, "https://api.anthropic.com", "claude-3-7-sonnet"),
        api_key="sk-ant",
        transport=httpx.MockTransport(anthropic_handler),
    )
    anthropic.generate(req)
    assert "think" not in captured_anthropic
    assert "thinking_mode" not in captured_anthropic

    captured_gemini: dict[str, Any] = {}

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        captured_gemini.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "{}"}]}}]},
        )

    gemini = GeminiProvider(
        _cfg(ProviderType.GEMINI, "https://generativelanguage.googleapis.com", "gemini-2.5-flash"),
        api_key="gem-key",
        transport=httpx.MockTransport(gemini_handler),
    )
    gemini.generate(req)
    assert "think" not in captured_gemini
    assert "thinking_mode" not in captured_gemini
