"""Unit tests for OllamaProvider and provider registry."""

from __future__ import annotations

import json

import httpx
import pytest

from sage.core.exceptions import ProviderError, StorageError, ValidationError
from sage.core.security import utc_now_iso
from sage.domain.entities import ModelConfiguration
from sage.domain.enums import ProviderType, RuntimeMode
from sage.providers.base import LLMMessage, LLMRequest
from sage.providers.ollama import OllamaProvider
from sage.providers.openai_compatible import OpenAICompatibleProvider
from sage.providers.registry import create_provider


def _make_config(
    model_identifier: str = "qwen3:4b",
    provider_type: ProviderType = ProviderType.OLLAMA,
    runtime_mode: RuntimeMode = RuntimeMode.EXTERNAL,
) -> ModelConfiguration:
    ts = utc_now_iso()
    return ModelConfiguration(
        id="mc-1",
        name="Test Model",
        provider_type=provider_type,
        runtime_mode=runtime_mode,
        endpoint="http://localhost:11434",
        model_identifier=model_identifier,
        context_window=8192,
        generation_params={"temperature": 0.1},
        is_default=True,
        created_at=ts,
        updated_at=ts,
    )


def test_ollama_health_check_states() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(
            200,
            json={"models": [{"name": "qwen3:4b"}, {"name": "llama3.2:latest"}]},
        )

    provider = OllamaProvider(_make_config("qwen3:4b"), transport=httpx.MockTransport(handler))
    health = provider.health_check()
    assert health.healthy is True
    assert health.model_available is True
    assert "qwen3:4b" in health.available_models

    # :latest suffix match
    latest_provider = OllamaProvider(
        _make_config("llama3.2"), transport=httpx.MockTransport(handler)
    )
    assert latest_provider.health_check().healthy is True

    # Missing model
    missing_provider = OllamaProvider(
        _make_config("mistral:7b"), transport=httpx.MockTransport(handler)
    )
    missing_health = missing_provider.health_check()
    assert missing_health.healthy is False
    assert missing_health.model_available is False

    # Unreachable endpoint
    def fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    down_provider = OllamaProvider(_make_config(), transport=httpx.MockTransport(fail_handler))
    down_health = down_provider.health_check()
    assert down_health.healthy is False
    assert "Failed to query Ollama" in down_health.detail

    # Malformed JSON / non-dict in /api/tags recovers as unhealthy
    def bad_json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"{not-json", request=request)

    bad_json_provider = OllamaProvider(
        _make_config(), transport=httpx.MockTransport(bad_json_handler)
    )
    assert bad_json_provider.health_check().healthy is False

    def wrong_shape_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": "not-a-list"}, request=request)

    wrong_shape_provider = OllamaProvider(
        _make_config(), transport=httpx.MockTransport(wrong_shape_handler)
    )
    assert wrong_shape_provider.health_check().healthy is False


def test_ollama_generate_and_pull() -> None:
    captured_payloads: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/chat":
            captured_payloads.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(
                200,
                json={
                    "model": "qwen3:4b",
                    "message": {"role": "assistant", "content": '{"summary": "ok"}'},
                    "prompt_eval_count": 42,
                    "eval_count": 12,
                    "total_duration": 250_000_000,
                    "done_reason": "stop",
                },
            )
        if request.url.path == "/api/pull":
            return httpx.Response(200, json={"status": "success"})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:4b"}]})
        return httpx.Response(404)

    provider = OllamaProvider(
        _make_config(runtime_mode=RuntimeMode.MANAGED),
        transport=httpx.MockTransport(handler),
    )
    resp = provider.generate(
        LLMRequest(
            system_prompt="Return JSON.",
            messages=[LLMMessage(role="user", content="Analyze")],
            json_schema={"type": "object"},
            max_tokens=512,
        )
    )
    assert resp.content == '{"summary": "ok"}'
    assert resp.prompt_tokens == 42
    assert resp.completion_tokens == 12
    assert resp.duration_ms == 250
    assert captured_payloads[0]["format"] == {"type": "object"}
    assert captured_payloads[0]["options"] == {
        "temperature": 0.1,
        "num_ctx": 8192,
        "num_predict": 512,
    }

    pulled = provider.pull_model("qwen3:4b")
    assert pulled.healthy is True

    with pytest.raises(ValidationError):
        provider.pull_model("   ")


def test_ollama_generate_http_error_and_registry() -> None:
    def err_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="internal error", request=request)

    provider = OllamaProvider(_make_config(), transport=httpx.MockTransport(err_handler))
    with pytest.raises(StorageError):
        provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="hi")]))

    provider_compat = create_provider(_make_config(provider_type=ProviderType.OPENAI_COMPATIBLE))
    assert isinstance(provider_compat, OpenAICompatibleProvider)


def test_ollama_context_window_overrides_stale_num_ctx_and_rejects_malformed_chat() -> None:
    captured: list[dict[str, object]] = []
    cfg = _make_config().model_copy(
        update={
            "context_window": 16384,
            "generation_params": {"temperature": 0.3, "num_ctx": 2048},
        }
    )

    def ok_handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"message": {"content": "hi"}})

    provider = OllamaProvider(cfg, transport=httpx.MockTransport(ok_handler))
    provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="hello")]))
    assert captured[0]["options"] == {"temperature": 0.3, "num_ctx": 16384}

    provider.generate(
        LLMRequest(messages=[LLMMessage(role="user", content="hello")], force_json=True)
    )
    assert captured[1]["think"] is False

    def bad_chat_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": "not-a-dict"})

    bad_provider = OllamaProvider(cfg, transport=httpx.MockTransport(bad_chat_handler))
    with pytest.raises(StorageError):
        bad_provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="hello")]))


def test_ollama_thinking_mode_options_and_legacy_fallback() -> None:
    captured: list[dict[str, object]] = []

    def ok_handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json={"message": {"content": "ok"}})

    transport = httpx.MockTransport(ok_handler)

    # Auto (default): omits think for plain text, disables for structured JSON on qwen3
    auto_cfg = _make_config().model_copy(update={"provider_config": {"thinking_mode": "auto"}})
    auto_provider = OllamaProvider(auto_cfg, transport=transport)
    resp_plain = auto_provider.generate(
        LLMRequest(messages=[LLMMessage(role="user", content="hello")])
    )
    assert "think" not in captured[-1]
    assert resp_plain.raw_metadata["thinking_mode"] == "default"

    resp_json = auto_provider.generate(
        LLMRequest(messages=[LLMMessage(role="user", content="hello")], force_json=True)
    )
    assert captured[-1]["think"] is False
    assert resp_json.raw_metadata["thinking_mode"] == "disabled"

    # Enabled: forces think=True even for structured JSON
    enabled_cfg = _make_config().model_copy(
        update={"provider_config": {"thinking_mode": "enabled"}}
    )
    resp_enabled = OllamaProvider(enabled_cfg, transport=transport).generate(
        LLMRequest(messages=[LLMMessage(role="user", content="hello")], force_json=True)
    )
    assert captured[-1]["think"] is True
    assert resp_enabled.raw_metadata["thinking_mode"] == "enabled"

    # Disabled: forces think=False even on non-thinking model + plain text
    disabled_cfg = _make_config(model_identifier="llama3.2").model_copy(
        update={"provider_config": {"thinking_mode": "disabled"}}
    )
    resp_disabled = OllamaProvider(disabled_cfg, transport=transport).generate(
        LLMRequest(messages=[LLMMessage(role="user", content="hello")])
    )
    assert captured[-1]["think"] is False
    assert resp_disabled.raw_metadata["thinking_mode"] == "disabled"

    # Legacy boolean provider_config["think"] still honored
    legacy_cfg = _make_config().model_copy(update={"provider_config": {"think": True}})
    resp_legacy = OllamaProvider(legacy_cfg, transport=transport).generate(
        LLMRequest(messages=[LLMMessage(role="user", content="hello")], force_json=True)
    )
    assert captured[-1]["think"] is True
    assert resp_legacy.raw_metadata["thinking_mode"] == "enabled"


def test_ollama_timeout_classified_as_timeout_not_connection() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    provider = OllamaProvider(_make_config(), transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="hello")]))
    assert exc_info.value.error_kind == "timeout"
    assert "request timed out" in str(exc_info.value)
    assert "connection failed" not in str(exc_info.value)
