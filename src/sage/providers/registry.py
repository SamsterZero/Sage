"""Provider factory resolving ModelConfiguration to a ModelProvider."""

from __future__ import annotations

import httpx

from sage.core.exceptions import ValidationError
from sage.domain.entities import ModelConfiguration
from sage.domain.enums import ProviderType
from sage.providers.base import ModelProvider
from sage.providers.ollama import OllamaProvider


def create_provider(
    config: ModelConfiguration,
    transport: httpx.BaseTransport | None = None,
) -> ModelProvider:
    if config.provider_type == ProviderType.OLLAMA:
        return OllamaProvider(config, transport=transport)
    raise ValidationError(
        f"Provider '{config.provider_type.value}' is not yet implemented in this version"
    )
