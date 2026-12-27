"""Integration tests for /api/v1/models endpoints."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from sage.api.app import create_app
from sage.api.deps import get_model_service
from sage.core.config import Settings
from sage.core.exceptions import ValidationError
from sage.services.model_service import ModelService
from sage.storage.postgres.repos import PostgresModelConfigRepository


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
            PostgresModelConfigRepository(app.state.db),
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


def test_models_validation_ssrf_and_partial_patch(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        # Whitespace-only name / model_identifier rejected (422)
        assert (
            client.post(
                "/api/v1/models",
                json={
                    "name": "   ",
                    "endpoint": "http://localhost:11434",
                    "model_identifier": "qwen3:4b",
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/models",
                json={
                    "name": "Valid",
                    "endpoint": "http://localhost:11434",
                    "model_identifier": "   ",
                },
            ).status_code
            == 422
        )
        # Invalid port / scheme / disallowed host rejected (422)
        for bad_endpoint in (
            "ftp://localhost:11434",
            "http://localhost:notaport",
            "http://169.254.169.254",
        ):
            assert (
                client.post(
                    "/api/v1/models",
                    json={
                        "name": "Bad Endpoint",
                        "endpoint": bad_endpoint,
                        "model_identifier": "qwen3:4b",
                    },
                ).status_code
                == 422
            )

        # Trimmed create + partial patch preserves other fields
        created = client.post(
            "/api/v1/models",
            json={
                "name": "  Local Ollama  ",
                "endpoint": "http://localhost:11434/",
                "model_identifier": "  qwen3:4b  ",
            },
        )
        assert created.status_code == 201
        mid = created.json()["id"]
        assert created.json()["name"] == "Local Ollama"
        assert created.json()["model_identifier"] == "qwen3:4b"
        assert created.json()["endpoint"] == "http://localhost:11434"

        patched = client.patch(f"/api/v1/models/{mid}", json={"name": "Renamed"})
        assert patched.status_code == 200
        assert patched.json()["name"] == "Renamed"
        assert patched.json()["endpoint"] == "http://localhost:11434"


def test_non_loopback_host_requires_api_key(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        create_app(Settings(data_dir=tmp_path, host="0.0.0.0", api_key=None))


def test_multi_provider_endpoints_and_assignments(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        providers = client.get("/api/v1/models/providers")
        assert providers.status_code == 200
        assert any(p["provider_type"] == "openai" for p in providers.json())

        assignments = client.get("/api/v1/models/assignments")
        assert assignments.status_code == 200
        assert assignments.json() == []

        models = client.get("/api/v1/models").json()
        default_id = models[0]["id"]
        put_res = client.put(
            "/api/v1/models/assignments/problem_analyst",
            json={"model_config_id": default_id},
        )
        assert put_res.status_code == 200
        assert put_res.json()["model_config_id"] == default_id

        del_res = client.delete("/api/v1/models/assignments/problem_analyst")
        assert del_res.status_code == 204


def test_list_models_empty_returns_200_and_providers_route_not_matched_as_id(
    tmp_path: Path,
) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        for model in client.get("/api/v1/models").json():
            assert client.delete(f"/api/v1/models/{model['id']}").status_code == 204

        empty_models = client.get("/api/v1/models")
        assert empty_models.status_code == 200
        assert empty_models.json() == []

        providers = client.get("/api/v1/models/providers")
        assert providers.status_code == 200
        assert len(providers.json()) >= 8
