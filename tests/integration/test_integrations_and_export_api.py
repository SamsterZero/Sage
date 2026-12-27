"""Integration tests for Phase 7 external automation, MOM ingestion, and JSON/Markdown exports."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from sage.agents.registry import default_agents
from sage.api.app import create_app
from sage.core.config import Settings
from sage.domain.entities import ModelConfiguration
from sage.providers.registry import create_provider
from sage.worker.main import SageWorker


def _mock_ollama_handler(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/chat":
        payload = json.dumps(
            {
                "executive_summary": "Support triage takes too long.",
                "business_objectives": ["Reduce ticket triage time by 50%"],
                "stakeholders": [
                    {
                        "name_or_role": "Support Lead (Owner)",
                        "interests": ["Fast triage"],
                        "influence": "high",
                    }
                ],
                "current_situation": "Manual inbox sorting.",
                "identified_problems": ["No routing rules"],
                "functional_requirements": [
                    {"id": "FR-1", "description": "Auto-tag incoming tickets", "priority": "must"}
                ],
                "non_functional_requirements": [
                    {"id": "NFR-1", "description": "Audit log for routing", "priority": "should"}
                ],
                "constraints": ["Must use existing helpdesk"],
                "assumptions": ["Tickets include category metadata"],
                "open_questions": ["What SLA applies to VIP accounts?"],
                "source_references": [],
            }
        )
        return httpx.Response(
            200,
            json={
                "model": "qwen3:4b",
                "message": {"role": "assistant", "content": payload},
                "prompt_eval_count": 100,
                "eval_count": 80,
                "total_duration": 10000000,
            },
            request=request,
        )
    return httpx.Response(200, json={"models": [{"name": "qwen3:4b"}]}, request=request)


def test_integration_config_crud_and_secret_redaction(tmp_path: Path, monkeypatch: object) -> None:
    # Avoid touching the host OS keyring in tests
    monkeypatch_obj = monkeypatch  # type: ignore[assignment]
    stored: dict[str, str] = {}

    def fake_set(_self: object, ref: str, val: str) -> None:
        stored[ref] = val

    def fake_del(_self: object, ref: str) -> None:
        stored.pop(ref, None)

    monkeypatch_obj.setattr("sage.core.security.SecretResolver.set_local_secret", fake_set)  # type: ignore[attr-defined]
    monkeypatch_obj.setattr("sage.core.security.SecretResolver.delete_local_secret", fake_del)  # type: ignore[attr-defined]

    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        ws_id = client.get("/api/v1/workspaces").json()[0]["id"]
        created = client.post(
            f"/api/v1/workspaces/{ws_id}/integrations",
            json={
                "name": "MOM Webhook",
                "integration_type": "mom_import",
                "config": {"endpoint": "http://localhost:9000/hook"},
                "secret_value": "mom-top-secret-token",
            },
        )
        assert created.status_code == 201
        body = created.json()
        assert body["secret_ref"] is not None
        assert "mom-top-secret-token" not in json.dumps(body)
        assert stored[body["secret_ref"]] == "mom-top-secret-token"

        listed = client.get(f"/api/v1/workspaces/{ws_id}/integrations")
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        patched = client.patch(
            f"/api/v1/integrations/{body['id']}",
            json={"is_enabled": False, "clear_secret": True},
        )
        assert patched.status_code == 200
        assert patched.json()["is_enabled"] is False
        assert patched.json()["secret_ref"] is None
        assert body["secret_ref"] not in stored

        # Combining external secret_ref + secret_value is rejected on create and update
        bad_create = client.post(
            f"/api/v1/workspaces/{ws_id}/integrations",
            json={
                "name": "Bad Integration",
                "integration_type": "webhook",
                "secret_ref": "EXTERNAL_SECRET",
                "secret_value": "should-not-overwrite",
            },
        )
        assert bad_create.status_code == 422
        assert "EXTERNAL_SECRET" not in stored

        # Embedded credentials in config are rejected on create
        bad_cfg = client.post(
            f"/api/v1/workspaces/{ws_id}/integrations",
            json={
                "name": "Plaintext Config",
                "integration_type": "webhook",
                "config": {"nested": {"api_key": "plaintext-leak"}},
            },
        )
        assert bad_cfg.status_code == 422

        # External secret_ref is preserved on clear_secret and delete
        stored["EXTERNAL_SECRET"] = "keep-me"
        ext = client.post(
            f"/api/v1/workspaces/{ws_id}/integrations",
            json={
                "name": "External Ref",
                "integration_type": "webhook",
                "secret_ref": "EXTERNAL_SECRET",
            },
        )
        assert ext.status_code == 201
        ext_id = ext.json()["id"]

        bad_patch = client.patch(
            f"/api/v1/integrations/{ext_id}",
            json={"secret_ref": "EXTERNAL_SECRET", "secret_value": "nope"},
        )
        assert bad_patch.status_code == 422
        assert stored["EXTERNAL_SECRET"] == "keep-me"

        cleared_ext = client.patch(
            f"/api/v1/integrations/{ext_id}",
            json={"clear_secret": True},
        )
        assert cleared_ext.status_code == 200
        assert stored["EXTERNAL_SECRET"] == "keep-me"

        assert client.delete(f"/api/v1/integrations/{ext_id}").status_code == 204
        assert stored["EXTERNAL_SECRET"] == "keep-me"

        deleted = client.delete(f"/api/v1/integrations/{body['id']}")
        assert deleted.status_code == 204


def test_mom_automation_ingest_and_json_markdown_exports(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        # 1. External MOM JSON transcript ingestion + auto-created project + queued run
        ingest_res = client.post(
            "/api/v1/integrations/mom/ingest",
            json={
                "transcript_json": {
                    "title": "Weekly Support Sync",
                    "segments": [
                        {"speaker": "Alice", "text": "Support triage takes 4 hours a day."},
                        {"speaker": "Bob", "text": "We need automated routing rules."},
                    ],
                },
                "start_analysis": True,
                "auto_advance": False,
            },
        )
        assert ingest_res.status_code == 201
        payload = ingest_res.json()
        project_id = payload["project"]["id"]
        assert payload["project"]["name"] == "Weekly Support Sync"
        assert payload["deduplicated"] is False
        assert payload["run"]["status"] == "queued"

        # 2. Duplicate MOM JSON into same project is reported cleanly
        dup_res = client.post(
            "/api/v1/integrations/mom/ingest",
            json={
                "project_id": project_id,
                "transcript_json": {
                    "title": "Weekly Support Sync",
                    "segments": [
                        {"speaker": "Alice", "text": "Support triage takes 4 hours a day."},
                        {"speaker": "Bob", "text": "We need automated routing rules."},
                    ],
                },
            },
        )
        assert dup_res.status_code == 201
        assert dup_res.json()["deduplicated"] is True

        # 3. MOM Markdown transcript into the same project
        md_res = client.post(
            "/api/v1/integrations/mom/ingest",
            json={
                "project_id": project_id,
                "filename": "followup_notes.md",
                "transcript_markdown": "# Follow-up\n**Alice**: SLA must be under 15 minutes.",
            },
        )
        assert md_res.status_code == 201
        assert md_res.json()["deduplicated"] is False

        # Replaying the second source returns the second source (not the first)
        md_dup_res = client.post(
            "/api/v1/integrations/mom/ingest",
            json={
                "project_id": project_id,
                "filename": "followup_notes.md",
                "transcript_markdown": "# Follow-up\n**Alice**: SLA must be under 15 minutes.",
            },
        )
        assert md_dup_res.status_code == 201
        assert md_dup_res.json()["deduplicated"] is True
        assert md_dup_res.json()["source"]["id"] == md_res.json()["source"]["id"]

        # 4. Run worker once to produce Problem Brief artifact
        def factory(cfg: ModelConfiguration):
            return create_provider(cfg, transport=httpx.MockTransport(_mock_ollama_handler))

        worker = SageWorker(app.state.db, default_agents(), provider_factory=factory)
        assert worker.run_once() is True

        artifacts = client.get(f"/api/v1/analyses/{payload['run']['id']}/artifacts").json()
        artifact_id = artifacts[0]["id"]

        # 5. Export single artifact as JSON & Markdown
        art_json = client.get(f"/api/v1/artifacts/{artifact_id}/export?format=json")
        assert art_json.status_code == 200
        assert art_json.json()["artifact_type"] == "problem_brief"

        art_md = client.get(f"/api/v1/artifacts/{artifact_id}/export?format=markdown")
        assert art_md.status_code == 200
        assert "text/markdown" in art_md.headers["content-type"]
        assert "## Problem Brief" in art_md.text
        assert "Support triage takes too long." in art_md.text

        # 6. Export full project as JSON & Markdown
        proj_json = client.get(f"/api/v1/projects/{project_id}/export?format=json")
        assert proj_json.status_code == 200
        assert proj_json.json()["project"]["id"] == project_id
        assert len(proj_json.json()["artifacts"]) == 1

        proj_md = client.get(f"/api/v1/projects/{project_id}/export?format=markdown")
        assert proj_md.status_code == 200
        assert "# Weekly Support Sync" in proj_md.text
        assert "## Problem Brief" in proj_md.text
