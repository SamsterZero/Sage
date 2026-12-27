"""Ingestion dispatch and deterministic text chunking."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sage.domain.enums import SourceType
from sage.ingestion.parsers.base import ExtractedSegment, ParsedDocument
from sage.ingestion.parsers.document_parsers import parse_docx, parse_pdf
from sage.ingestion.parsers.text_parsers import parse_manual, parse_markdown, parse_mom_json


@dataclass(frozen=True)
class ChunkDraft:
    chunk_index: int
    content: str
    location: dict[str, Any]
    token_estimate: int


@dataclass(frozen=True)
class IngestedContent:
    chunks: list[ChunkDraft]
    metadata: dict[str, Any]


def estimate_tokens(text: str) -> int:
    """Fast heuristic token estimate (~4 chars/token) for context budgeting."""
    return max(1, (len(text) + 3) // 4)


def _split_oversized(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    parts: list[str] = []
    start = 0
    step = max(1, max_chars - overlap_chars)
    while start < len(text):
        end = min(len(text), start + max_chars)
        parts.append(text[start:end].strip())
        if end >= len(text):
            break
        start += step
    return [p for p in parts if p]


def chunk_segments(
    segments: list[ExtractedSegment],
    max_chars: int = 1800,
    overlap_chars: int = 150,
) -> list[ChunkDraft]:
    """Pack extracted segments into bounded chunks while preserving provenance."""
    drafts: list[ChunkDraft] = []
    buffer: list[str] = []
    buffer_location: dict[str, Any] = {}
    buffer_len = 0

    def flush() -> None:
        nonlocal buffer_len, buffer_location
        if not buffer:
            return
        combined = "\n\n".join(buffer).strip()
        if combined:
            drafts.append(
                ChunkDraft(
                    chunk_index=len(drafts),
                    content=combined,
                    location=buffer_location,
                    token_estimate=estimate_tokens(combined),
                )
            )
        buffer.clear()
        buffer_location = {}
        buffer_len = 0

    for seg in segments:
        text = seg.content.strip()
        if not text:
            continue
        if len(text) > max_chars:
            flush()
            for piece in _split_oversized(text, max_chars, overlap_chars):
                drafts.append(
                    ChunkDraft(
                        chunk_index=len(drafts),
                        content=piece,
                        location=dict(seg.location),
                        token_estimate=estimate_tokens(piece),
                    )
                )
            continue

        added_len = len(text) + (2 if buffer else 0)
        if buffer and buffer_len + added_len > max_chars:
            flush()

        if not buffer:
            buffer_location = dict(seg.location)
        buffer.append(text)
        buffer_len += len(text) + (2 if len(buffer) > 1 else 0)

    flush()
    return drafts


def parse_source_bytes(source_type: SourceType, raw: bytes) -> ParsedDocument:
    """Dispatch raw bytes to the parser matching source_type."""
    if source_type == SourceType.MANUAL:
        return parse_manual(raw)
    if source_type == SourceType.MOM_JSON:
        return parse_mom_json(raw)
    if source_type == SourceType.MOM_MARKDOWN:
        return parse_markdown(raw, is_mom=True)
    if source_type == SourceType.MARKDOWN:
        return parse_markdown(raw, is_mom=False)
    if source_type == SourceType.PDF:
        return parse_pdf(raw)
    if source_type == SourceType.DOCX:
        return parse_docx(raw)
    raise ValueError(f"Unsupported source_type: {source_type}")


def ingest_source_bytes(
    source_type: SourceType,
    raw: bytes,
    max_chars: int = 1800,
    overlap_chars: int = 150,
) -> IngestedContent:
    """Parse and chunk source content into database-ready chunk drafts."""
    parsed = parse_source_bytes(source_type, raw)
    chunks = chunk_segments(parsed.segments, max_chars=max_chars, overlap_chars=overlap_chars)
    return IngestedContent(chunks=chunks, metadata=parsed.metadata)
