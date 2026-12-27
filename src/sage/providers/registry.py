"""Provider registry, capability defaults, and factory."""

from __future__ import annotations

import httpx

from sage.core.exceptions import ValidationError
from sage.core.security import SecretResolver
from sage.domain.entities import ModelConfiguration, ProviderCapabilities
from sage.domain.enums import ProviderType
from sage.providers.anthropic import ANTHROPIC_DEFAULT_CAPABILITIES, AnthropicProvider
from sage.providers.base import ModelProvider, ProviderDescriptor
from sage.providers.gemini import GEMINI_DEFAULT_CAPABILITIES, GeminiProvider
from sage.providers.ollama import OLLAMA_DEFAULT_CAPABILITIES, OllamaProvider
from sage.providers.openai_compatible import OpenAICompatibleProvider

PROVIDER_DESCRIPTORS: dict[ProviderType, ProviderDescriptor] = {
    ProviderType.OLLAMA: ProviderDescriptor(
        provider_type=ProviderType.OLLAMA,
        display_name="Ollama",
        category="local",
        default_endpoint="http://localhost:11434",
        requires_api_key=False,
        supports_discovery=True,
        supports_pull=True,
        default_capabilities=OLLAMA_DEFAULT_CAPABILITIES,
    ),
    ProviderType.LLAMACPP: ProviderDescriptor(
        provider_type=ProviderType.LLAMACPP,
        display_name="llama.cpp server",
        category="local",
        default_endpoint="http://localhost:8080",
        requires_api_key=False,
        supports_discovery=True,
        default_capabilities=ProviderCapabilities(
            text_generation=True,
            structured_json=True,
            tool_calling=False,
            streaming=True,
            embeddings=True,
            vision=False,
            model_discovery=True,
        ),
    ),
    ProviderType.LMSTUDIO: ProviderDescriptor(
        provider_type=ProviderType.LMSTUDIO,
        display_name="LM Studio",
        category="local",
        default_endpoint="http://localhost:1234",
        requires_api_key=False,
        supports_discovery=True,
        default_capabilities=ProviderCapabilities(
            text_generation=True,
            structured_json=True,
            tool_calling=True,
            streaming=True,
            embeddings=True,
            vision=False,
            model_discovery=True,
        ),
    ),
    ProviderType.VLLM: ProviderDescriptor(
        provider_type=ProviderType.VLLM,
        display_name="vLLM",
        category="local",
        default_endpoint="http://localhost:8001",
        requires_api_key=False,
        supports_discovery=True,
        default_capabilities=ProviderCapabilities(
            text_generation=True,
            structured_json=True,
            tool_calling=True,
            streaming=True,
            embeddings=True,
            vision=False,
            model_discovery=True,
        ),
    ),
    ProviderType.OPENAI: ProviderDescriptor(
        provider_type=ProviderType.OPENAI,
        display_name="OpenAI",
        category="cloud",
        default_endpoint="https://api.openai.com",
        requires_api_key=True,
        supports_discovery=True,
        default_capabilities=ProviderCapabilities(
            text_generation=True,
            structured_json=True,
            tool_calling=True,
            streaming=True,
            embeddings=True,
            vision=True,
            model_discovery=True,
        ),
    ),
    ProviderType.ANTHROPIC: ProviderDescriptor(
        provider_type=ProviderType.ANTHROPIC,
        display_name="Anthropic",
        category="cloud",
        default_endpoint="https://api.anthropic.com",
        requires_api_key=True,
        supports_discovery=True,
        default_capabilities=ANTHROPIC_DEFAULT_CAPABILITIES,
    ),
    ProviderType.GEMINI: ProviderDescriptor(
        provider_type=ProviderType.GEMINI,
        display_name="Google Gemini",
        category="cloud",
        default_endpoint="https://generativelanguage.googleapis.com",
        requires_api_key=True,
        supports_discovery=True,
        default_capabilities=GEMINI_DEFAULT_CAPABILITIES,
    ),
    ProviderType.OPENAI_COMPATIBLE: ProviderDescriptor(
        provider_type=ProviderType.OPENAI_COMPATIBLE,
        display_name="OpenAI-Compatible",
        category="generic",
        default_endpoint="http://localhost:8000",
        requires_api_key=False,
        supports_discovery=True,
        default_capabilities=ProviderCapabilities(
            text_generation=True,
            structured_json=True,
            tool_calling=False,
            streaming=True,
            embeddings=False,
            vision=False,
            model_discovery=True,
        ),
    ),
}

CLOUD_PROVIDER_DEFAULT_HOSTS: dict[ProviderType, frozenset[str]] = {
    ProviderType.OPENAI: frozenset({"api.openai.com"}),
    ProviderType.ANTHROPIC: frozenset({"api.anthropic.com"}),
    ProviderType.GEMINI: frozenset({"generativelanguage.googleapis.com"}),
}


def list_provider_descriptors() -> list[ProviderDescriptor]:
    return list(PROVIDER_DESCRIPTORS.values())


def default_capabilities_for(provider_type: ProviderType) -> ProviderCapabilities:
    return PROVIDER_DESCRIPTORS[provider_type].default_capabilities


def create_provider(
    config: ModelConfiguration,
    transport: httpx.BaseTransport | None = None,
    secret_resolver: SecretResolver | None = None,
) -> ModelProvider:
    resolver = secret_resolver or SecretResolver()
    api_key = resolver.resolve(config.secret_ref)

    if config.provider_type == ProviderType.OLLAMA:
        return OllamaProvider(config, transport=transport)
    if config.provider_type in {
        ProviderType.LLAMACPP,
        ProviderType.LMSTUDIO,
        ProviderType.VLLM,
        ProviderType.OPENAI,
        ProviderType.OPENAI_COMPATIBLE,
    }:
        return OpenAICompatibleProvider(config, api_key=api_key, transport=transport)
    if config.provider_type == ProviderType.ANTHROPIC:
        return AnthropicProvider(config, api_key=api_key, transport=transport)
    if config.provider_type == ProviderType.GEMINI:
        return GeminiProvider(config, api_key=api_key, transport=transport)
    raise ValidationError(f"Unsupported provider type: '{config.provider_type.value}'")
