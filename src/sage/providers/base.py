"""Provider-agnostic LLM interfaces and request/response contracts."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, Field

from sage.domain.enums import RuntimeMode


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
    timeout_seconds: float = 120.0


class LLMResponse(BaseModel):
    content: str
    model_identifier: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    duration_ms: int | None = None
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class ModelHealth(BaseModel):
    healthy: bool
    endpoint: str
    model_identifier: str
    model_available: bool
    runtime_mode: RuntimeMode
    detail: str
    available_models: list[str] = Field(default_factory=list)


class ModelProvider(Protocol):
    """Interchangeable model provider interface."""

    def health_check(self) -> ModelHealth: ...
    def generate(self, request: LLMRequest) -> LLMResponse: ...
    def list_models(self) -> list[str]: ...
    def pull_model(self, model_identifier: str) -> ModelHealth: ...
