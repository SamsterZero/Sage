"""Parsers for PDF and DOCX documents."""

from __future__ import annotations

import io
from typing import Any

from docx import Document
from pypdf import PdfReader

from sage.core.exceptions import ValidationError
from sage.ingestion.parsers.base import ExtractedSegment, ParsedDocument


def parse_pdf(raw: bytes) -> ParsedDocument:
    try:
        reader = PdfReader(io.BytesIO(raw))
    except Exception as exc:
        raise ValidationError(f"Unable to read PDF document: {exc}") from exc

    segments: list[ExtractedSegment] = []
    for page_num, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            segments.append(ExtractedSegment(content=text, location={"page": page_num}))

    if not segments:
        raise ValidationError("PDF document contains no extractable text")

    return ParsedDocument(
        segments=segments,
        metadata={"format": "pdf", "page_count": len(reader.pages)},
    )


def parse_docx(raw: bytes) -> ParsedDocument:
    try:
        doc = Document(io.BytesIO(raw))
    except Exception as exc:
        raise ValidationError(f"Unable to read DOCX document: {exc}") from exc

    segments: list[ExtractedSegment] = []
    current_section = "document"
    for idx, para in enumerate(doc.paragraphs):
        text = para.text.strip()
        if not text:
            continue
        style_name = para.style.name if para.style else ""
        if style_name and style_name.lower().startswith("heading"):
            current_section = text
        location: dict[str, Any] = {"section": current_section, "paragraph_index": idx}
        segments.append(ExtractedSegment(content=text, location=location))

    for t_idx, table in enumerate(doc.tables):
        rows_text: list[str] = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                rows_text.append(" | ".join(cells))
        if rows_text:
            segments.append(
                ExtractedSegment(
                    content="\n".join(rows_text),
                    location={"section": current_section, "table_index": t_idx},
                )
            )

    if not segments:
        raise ValidationError("DOCX document contains no extractable text")

    return ParsedDocument(
        segments=segments,
        metadata={"format": "docx", "segment_count": len(segments)},
    )
