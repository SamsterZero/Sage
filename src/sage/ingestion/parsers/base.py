"""Data structures for parsed source segments."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ExtractedSegment:
    """A logical text unit extracted from a source with provenance location."""

    content: str
    location: dict[str, Any] = field(default_factory=dict[str, Any])


@dataclass(frozen=True)
class ParsedDocument:
    """Result of parsing a source file or manual input."""

    segments: list[ExtractedSegment]
    metadata: dict[str, Any] = field(default_factory=dict[str, Any])
