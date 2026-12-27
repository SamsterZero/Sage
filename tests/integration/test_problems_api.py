"""Integration tests for frictionless problem-first intake (/api/v1/problems)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from sage.api.app import create_app
from sage.core.config import Settings


def test_problem_intake_auto_workspace_project_multifile_and_dedup(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        # 1. Empty problem rejected (422)
        empty_resp = client.post("/api/v1/problems", data={"title": "Empty"})
        assert empty_resp.status_code == 422

        # 2. Create problem with description + multiple files (including a duplicate file)
        md_bytes = b"# Background\nManual reconciliation takes 12 hours/week."
        json_bytes = json.dumps({"notes": "ERP export is CSV only."}).encode("utf-8")

        resp = client.post(
            "/api/v1/problems",
            data={
                "title": "Invoice Reconciliation Bottleneck",
                "description": "Finance spends too long matching invoices manually.",
                "start_analysis": "true",
            },
            files=[
                ("files", ("context.md", md_bytes, "text/markdown")),
                ("files", ("context_dup.md", md_bytes, "text/markdown")),
                ("files", ("erp_notes.json", json_bytes, "application/json")),
            ],
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["workspace"]["slug"] == "personal"
        assert body["project"]["name"] == "Invoice Reconciliation Bottleneck"
        assert body["project"]["client_id"] is None
        assert len(body["sources"]) == 3  # manual + context.md + erp_notes.json
        statuses = {o["filename"]: o["status"] for o in body["file_outcomes"]}
        assert statuses["context.md"] == "ingested"
        assert statuses["context_dup.md"] == "duplicate"
        assert statuses["erp_notes.json"] == "ingested"
        assert body["run"] is not None
        assert body["run"]["status"] == "queued"
        assert body["run"]["current_stage"] == "problem_analysis"

        # 3. Auto-derived title from first file when title and description are omitted
        file_only = client.post(
            "/api/v1/problems",
            data={"start_analysis": "false"},
            files=[
                ("files", ("onboarding_issues.txt", b"Slow customer onboarding.", "text/plain"))
            ],
        )
        assert file_only.status_code == 201
        assert file_only.json()["project"]["name"] == "onboarding_issues"
        assert file_only.json()["run"] is None
