"""Unit tests for source parsers (manual, Markdown, MOM JSON, PDF, DOCX) and chunker."""

from __future__ import annotations

import io
import json

import pytest
from docx import Document

from sage.core.exceptions import ValidationError
from sage.domain.enums import SourceType
from sage.ingestion.pipeline import chunk_segments, ingest_source_bytes, parse_source_bytes


def _build_minimal_pdf(text: str) -> bytes:
    """Build a minimal single-page PDF containing extractable Helvetica text."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    trailer = f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    out.extend(trailer.encode("ascii"))
    return bytes(out)


def _build_docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("Problem Overview", level=1)
    doc.add_paragraph("Manual billing takes 12 hours per week.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Step"
    table.cell(0, 1).text = "Owner"
    table.cell(1, 0).text = "Reconcile"
    table.cell(1, 1).text = "Finance"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_parse_manual_and_markdown() -> None:
    manual = parse_source_bytes(SourceType.MANUAL, b"We need faster onboarding.")
    assert len(manual.segments) == 1
    assert manual.segments[0].location == {"section": "manual_input"}

    md_raw = b"# Context\nLine one.\n\n## Pain Points\nSlow approvals."
    md = parse_source_bytes(SourceType.MARKDOWN, md_raw)
    assert len(md.segments) == 2
    assert md.segments[0].location["heading"] == "Context"
    assert md.segments[1].location["heading"] == "Pain Points"

    with pytest.raises(ValidationError):
        parse_source_bytes(SourceType.MANUAL, b"   ")


def test_parse_mom_json() -> None:
    payload = {
        "title": "Weekly Ops Sync",
        "segments": [
            {"speaker": "Alice", "timestamp": "00:01:10", "text": "Invoices are delayed."},
            {"speaker": "Bob", "timestamp": "00:02:05", "text": "We export CSVs manually."},
        ],
    }
    parsed = parse_source_bytes(SourceType.MOM_JSON, json.dumps(payload).encode("utf-8"))
    assert len(parsed.segments) == 2
    assert "Alice [00:01:10]: Invoices are delayed." in parsed.segments[0].content
    assert parsed.metadata["speakers"] == ["Alice", "Bob"]

    with pytest.raises(ValidationError):
        parse_source_bytes(SourceType.MOM_JSON, b"{not valid json")


def test_parse_pdf_and_docx() -> None:
    pdf_bytes = _build_minimal_pdf("Hello SAGE PDF")
    pdf_doc = parse_source_bytes(SourceType.PDF, pdf_bytes)
    assert pdf_doc.metadata["page_count"] == 1
    assert "Hello SAGE PDF" in pdf_doc.segments[0].content
    assert pdf_doc.segments[0].location == {"page": 1}

    docx_bytes = _build_docx_bytes()
    docx_doc = parse_source_bytes(SourceType.DOCX, docx_bytes)
    combined = "\n".join(s.content for s in docx_doc.segments)
    assert "Manual billing takes 12 hours per week." in combined
    assert "Reconcile | Finance" in combined


def test_chunking_oversized_segment() -> None:
    long_text = "word " * 500
    ingested = ingest_source_bytes(
        SourceType.MANUAL,
        long_text.encode("utf-8"),
        max_chars=400,
        overlap_chars=50,
    )
    assert len(ingested.chunks) > 1
    assert all(c.token_estimate >= 1 for c in ingested.chunks)
    assert [c.chunk_index for c in ingested.chunks] == list(range(len(ingested.chunks)))

    empty_chunks = chunk_segments([])
    assert empty_chunks == []
