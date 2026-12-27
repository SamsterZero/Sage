"""Integration tests for /api/v1/models endpoints."""

from __future__ import annotations

from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from sage.api.app import create_app
from sage.api.deps import get_model_service
from sage.core.config import Settings
from sage.services.model_service import ModelService
from sage.storage.sqlite.repos import SQLiteModelConfigRepository


def test_models_crud_health_and_pull_api(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:4b"}]})
        if request.url.path == "/api/pull":
            return httpx.Response(200, json={"status": "success"})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    app = create_app(Settings(data_dir=tmp_path))

    with TestClient(app) as client:
        app.dependency_overrides[get_model_service] = lambda: ModelService(
            SQLiteModelConfigRepository(app.state.db),
            transport=transport,
        )

        # Default qwen3:4b seeded on startup
        models = client.get("/api/v1/models").json()
        assert len(models) == 1
        default_id = models[0]["id"]
        assert models[0]["model_identifier"] == "qwen3:4b"

        # Runtime health check
        health_resp = client.post(f"/api/v1/models/{default_id}/health")
        assert health_resp.status_code == 200
        assert health_resp.json()["healthy"] is True
        assert health_resp.json()["model_available"] is True

        # Create managed model config and set as default
        create_resp = client.post(
            "/api/v1/models",
            json={
                "name": "Managed Qwen",
                "provider_type": "ollama",
                "runtime_mode": "managed",
                "endpoint": "http://ollama:11434",
                "model_identifier": "qwen3:4b",
                "context_window": 4096,
                "is_default": True,
            },
        )
        assert create_resp.status_code == 201
        new_id = create_resp.json()["id"]

        # Old default is now false
        old = client.get(f"/api/v1/models/{default_id}").json()
        assert old["is_default"] is False

        # Pull model
        pull_resp = client.post(f"/api/v1/models/{new_id}/pull")
        assert pull_resp.status_code == 200
        assert pull_resp.json()["healthy"] is True

        # Delete
        assert client.delete(f"/api/v1/models/{new_id}").status_code == 204
        assert client.get(f"/api/v1/models/{new_id}").status_code == 404
