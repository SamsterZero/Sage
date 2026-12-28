"""Provider-agnostic LLM interfaces, capability descriptors, and HTTP error helpers."""

from __future__ import annotations

from typing import Any, Literal, Protocol, cast

import httpx
from pydantic import BaseModel, Field

from sage.core.exceptions import ProviderError
from sage.domain.entities import ProviderCapabilities
from sage.domain.enums import ProviderErrorKind, ProviderType, RuntimeMode


class LLMMessage(BaseModel):
    role: str
    content: str


class LLMRequest(BaseModel):
    messages: list[LLMMessage]
    system_prompt: str | None = None
    json_schema: dict[str, Any] | None = None
    force_json: bool = False
    temperature: float | None = None
    max_tokens: int | None = None
    timeout_seconds: float = 600.0


class LLMResponse(BaseModel):
    content: str
    model_identifier: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    duration_ms: int | None = None
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class ModelHealth(BaseModel):
    healthy: bool
    provider_type: ProviderType = ProviderType.OLLAMA
    endpoint: str
    model_identifier: str
    model_available: bool
    runtime_mode: RuntimeMode
    detail: str
    error_kind: str | None = None
    supports_discovery: bool = True
    capabilities: ProviderCapabilities = Field(default_factory=ProviderCapabilities)
    available_models: list[str] = Field(default_factory=list)


class ProviderDescriptor(BaseModel):
    provider_type: ProviderType
    display_name: str
    category: Literal["local", "cloud", "generic"]
    default_endpoint: str
    requires_api_key: bool
    supports_discovery: bool
    supports_pull: bool = False
    default_capabilities: ProviderCapabilities


class ModelProvider(Protocol):
    """Interchangeable model provider interface."""

    def capabilities(self) -> ProviderCapabilities: ...
    def health_check(self) -> ModelHealth: ...
    def generate(self, request: LLMRequest) -> LLMResponse: ...
    def list_models(self) -> list[str]: ...
    def pull_model(self, model_identifier: str) -> ModelHealth: ...


def parse_json_dict(resp: httpx.Response, context: str) -> dict[str, Any]:
    """Parse an HTTP response body as a JSON object or raise ProviderError."""
    try:
        data = resp.json()
    except ValueError as exc:
        raise ProviderError(
            f"{context}: invalid JSON response: {exc}",
            error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
            retryable=True,
        ) from exc
    if not isinstance(data, dict):
        raise ProviderError(
            f"{context}: expected JSON object",
            error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
            retryable=True,
        )
    return cast(dict[str, Any], data)


def raise_for_http_error(exc: httpx.HTTPError, context: str) -> ProviderError:
    """Classify an httpx error into a non-retryable or retryable ProviderError."""
    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code
        if status_code in {401, 403}:
            return ProviderError(
                f"{context}: authentication failed (HTTP {status_code})",
                error_kind=ProviderErrorKind.AUTHENTICATION.value,
                retryable=False,
            )
        if status_code == 404:
            return ProviderError(
                f"{context}: endpoint or model not found (HTTP 404)",
                error_kind=ProviderErrorKind.MODEL_NOT_FOUND.value,
                retryable=False,
            )
        if status_code == 429:
            return ProviderError(
                f"{context}: rate limit exceeded (HTTP 429)",
                error_kind=ProviderErrorKind.RATE_LIMIT.value,
                retryable=True,
            )
        return ProviderError(
            f"{context}: HTTP {status_code}: {exc}",
            error_kind=ProviderErrorKind.RESPONSE_ERROR.value,
            retryable=status_code >= 500,
        )
    if isinstance(exc, httpx.TimeoutException):
        return ProviderError(
            f"{context}: request timed out: {exc}",
            error_kind=ProviderErrorKind.TIMEOUT.value,
            retryable=False,
        )
    if isinstance(exc, httpx.ConnectError):
        return ProviderError(
            f"{context}: connection failed: {exc}",
            error_kind=ProviderErrorKind.CONNECTION.value,
            retryable=False,
        )
    return ProviderError(
        f"{context}: {exc}",
        error_kind=ProviderErrorKind.CONNECTION.value,
        retryable=False,
    )
