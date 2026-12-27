"""Parsers for manual text, Markdown, MOM Markdown, and MOM JSON exports."""

from __future__ import annotations

import json
import re
from typing import Any, cast

from sage.core.exceptions import ValidationError
from sage.ingestion.parsers.base import ExtractedSegment, ParsedDocument

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


def _decode_utf8(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError("Source content must be valid UTF-8 text") from exc


def parse_manual(raw: bytes) -> ParsedDocument:
    text = _decode_utf8(raw).strip()
    if not text:
        raise ValidationError("Manual problem description cannot be empty")
    return ParsedDocument(
        segments=[ExtractedSegment(content=text, location={"section": "manual_input"})],
        metadata={"char_count": len(text)},
    )


def parse_markdown(raw: bytes, is_mom: bool = False) -> ParsedDocument:
    text = _decode_utf8(raw)
    lines = text.splitlines()
    segments: list[ExtractedSegment] = []
    current_heading = "root"
    buffer: list[str] = []
    block_start = 1

    def flush(end_line: int) -> None:
        joined = "\n".join(buffer).strip()
        if joined:
            segments.append(
                ExtractedSegment(
                    content=joined,
                    location={
                        "heading": current_heading,
                        "line_start": block_start,
                        "line_end": end_line,
                    },
                )
            )
        buffer.clear()

    for idx, line in enumerate(lines, start=1):
        match = _HEADING_RE.match(line.strip())
        if match:
            flush(idx - 1)
            current_heading = match.group(2).strip()
            block_start = idx
            buffer.append(line)
        else:
            if not buffer:
                block_start = idx
            buffer.append(line)
    flush(len(lines))

    if not segments:
        raise ValidationError("Markdown source contains no extractable text")

    return ParsedDocument(
        segments=segments,
        metadata={
            "format": "mom_markdown" if is_mom else "markdown",
            "segment_count": len(segments),
        },
    )


def _extract_mom_entries(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [
            cast(dict[str, Any], item)
            for item in cast(list[object], payload)
            if isinstance(item, dict)
        ]
    if isinstance(payload, dict):
        payload_dict = cast(dict[str, Any], payload)
        for key in ("segments", "utterances", "transcript", "entries", "messages"):
            candidate = payload_dict.get(key)
            if isinstance(candidate, list):
                return [
                    cast(dict[str, Any], item)
                    for item in cast(list[object], candidate)
                    if isinstance(item, dict)
                ]
    return []


def parse_mom_json(raw: bytes) -> ParsedDocument:
    text = _decode_utf8(raw)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid MOM JSON: {exc}") from exc

    entries = _extract_mom_entries(payload)
    segments: list[ExtractedSegment] = []
    speakers: set[str] = set()

    for idx, entry in enumerate(entries):
        body = str(
            entry.get("text") or entry.get("content") or entry.get("utterance") or ""
        ).strip()
        if not body:
            continue
        speaker = entry.get("speaker") or entry.get("author") or entry.get("name")
        timestamp = entry.get("timestamp") or entry.get("start") or entry.get("time")
        location: dict[str, Any] = {"entry_index": idx}
        prefix_parts: list[str] = []
        if speaker:
            speaker_str = str(speaker).strip()
            speakers.add(speaker_str)
            location["speaker"] = speaker_str
            prefix_parts.append(speaker_str)
        if timestamp is not None:
            ts_str = str(timestamp).strip()
            location["timestamp"] = ts_str
            prefix_parts.append(f"[{ts_str}]")

        rendered = f"{' '.join(prefix_parts)}: {body}" if prefix_parts else body
        segments.append(ExtractedSegment(content=rendered, location=location))

    if not segments:
        pretty = json.dumps(payload, indent=2, ensure_ascii=False).strip()
        if not pretty or pretty in ("{}", "[]"):
            raise ValidationError("MOM JSON source contains no extractable text")
        segments.append(ExtractedSegment(content=pretty, location={"entry_index": 0}))

    metadata: dict[str, Any] = {
        "format": "mom_json",
        "segment_count": len(segments),
        "speakers": sorted(speakers),
    }
    if isinstance(payload, dict):
        title = cast(dict[str, Any], payload).get("title")
        if title:
            metadata["title"] = str(title)
    return ParsedDocument(segments=segments, metadata=metadata)
