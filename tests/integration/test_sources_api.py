"""Integration tests for source ingestion, deduplication, and FTS5 search API."""

from __future__ import annotations

import io
import json
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from sage.api.app import create_app
from sage.core.config import Settings


def _make_docx() -> bytes:
    doc = Document()
    doc.add_paragraph("DOCX quarterly ops note.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pdf() -> bytes:
    stream = b"BT /F1 12 Tf 72 720 Td (Quarterly audit) Tj ET"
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


def test_source_ingestion_dedup_search_isolation_and_delete(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        ws_id = client.get("/api/v1/workspaces").json()[0]["id"]
        p1 = client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={"name": "Project Alpha"},
        ).json()["id"]
        p2 = client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={"name": "Project Beta"},
        ).json()["id"]

        # 1. Manual problem description
        m_resp = client.post(
            f"/api/v1/projects/{p1}/sources/manual",
            json={
                "name": "Initial Problem",
                "content": "Our warehouse inventory reconciliation takes three days.",
            },
        )
        assert m_resp.status_code == 201
        manual_src = m_resp.json()["source"]
        assert manual_src["processing_status"] == "processed"
        assert m_resp.json()["chunk_count"] == 1

        # Duplicate content in same project -> 409
        dup_resp = client.post(
            f"/api/v1/projects/{p1}/sources/manual",
            json={
                "name": "Duplicate Problem",
                "content": "Our warehouse inventory reconciliation takes three days.",
            },
        )
        assert dup_resp.status_code == 409

        # 2. Upload MOM JSON, PDF, DOCX to p1, and a different source to p2
        mom_payload = {
            "segments": [
                {"speaker": "Dana", "timestamp": "00:00:12", "text": "ERP sync fails nightly."}
            ]
        }
        mom_resp = client.post(
            f"/api/v1/projects/{p1}/sources/upload",
            files={"file": ("meeting.json", json.dumps(mom_payload).encode(), "application/json")},
            data={"source_type": "mom_json"},
        )
        assert mom_resp.status_code == 201

        pdf_resp = client.post(
            f"/api/v1/projects/{p1}/sources/upload",
            files={"file": ("brief.pdf", _make_pdf(), "application/pdf")},
        )
        assert pdf_resp.status_code == 201

        docx_resp = client.post(
            f"/api/v1/projects/{p1}/sources/upload",
            files={
                "file": (
                    "notes.docx",
                    _make_docx(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert docx_resp.status_code == 201

        # Upload into p2 with overlapping keyword to verify project isolation
        p2_resp = client.post(
            f"/api/v1/projects/{p2}/sources/manual",
            json={"name": "Beta Notes", "content": "Separate reconciliation issue in Beta."},
        )
        assert p2_resp.status_code == 201

        # 3. FTS5 search scoped to p1
        search_resp = client.get(
            f"/api/v1/projects/{p1}/sources/search",
            params={"q": "reconciliation (warehouse)!"},
        )
        assert search_resp.status_code == 200
        hits = search_resp.json()
        assert len(hits) == 1
        assert hits[0]["chunk"]["source_id"] == manual_src["id"]

        # List chunks for MOM source
        mom_id = mom_resp.json()["source"]["id"]
        chunks = client.get(f"/api/v1/sources/{mom_id}/chunks").json()
        assert len(chunks) == 1
        assert chunks[0]["location"]["speaker"] == "Dana"

        # 4. Delete manual source -> removed from FTS5 & disk
        assert client.delete(f"/api/v1/sources/{manual_src['id']}").status_code == 204
        after_del = client.get(
            f"/api/v1/projects/{p1}/sources/search",
            params={"q": "reconciliation"},
        ).json()
        assert after_del == []
