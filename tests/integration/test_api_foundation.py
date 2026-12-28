"""Integration tests for FastAPI v1 foundation endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from sage.api.app import create_app
from sage.core.config import Settings


def test_api_health_and_crud_lifecycle(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        # Health
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.json() == {
            "status": "ok",
            "database": "ok",
            "backend": "postgresql",
            "foreign_keys": True,
        }

        # Default personal workspace seeded
        ws_list = client.get("/api/v1/workspaces").json()
        assert len(ws_list) == 1
        assert ws_list[0]["slug"] == "personal"

        # Create second workspace
        ws_resp = client.post(
            "/api/v1/workspaces",
            json={"name": "Consulting", "slug": "consulting"},
        )
        assert ws_resp.status_code == 201
        ws_id = ws_resp.json()["id"]

        # Duplicate slug -> 409
        dup_resp = client.post(
            "/api/v1/workspaces",
            json={"name": "Dup", "slug": "consulting"},
        )
        assert dup_resp.status_code == 409

        # Create client in consulting workspace
        cl_resp = client.post(
            f"/api/v1/workspaces/{ws_id}/clients",
            json={"name": "Northstar Corp", "notes": "Retail"},
        )
        assert cl_resp.status_code == 201
        client_id = cl_resp.json()["id"]

        # Create project in consulting workspace linked to client
        pr_resp = client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={"name": "POS Modernization", "client_id": client_id},
        )
        assert pr_resp.status_code == 201
        project_id = pr_resp.json()["id"]

        # Cross-workspace client rejected (422)
        personal_id = ws_list[0]["id"]
        bad_pr = client.post(
            f"/api/v1/workspaces/{personal_id}/projects",
            json={"name": "Bad", "client_id": client_id},
        )
        assert bad_pr.status_code == 422

        # Unlink client via PATCH
        patch_resp = client.patch(
            f"/api/v1/projects/{project_id}",
            json={"client_id": None, "status": "completed"},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["client_id"] is None
        assert patch_resp.json()["status"] == "completed"

        # Delete project -> 204, then GET -> 404
        assert client.delete(f"/api/v1/projects/{project_id}").status_code == 204
        assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_api_key_authentication(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path, api_key="secret-123"))
    with TestClient(app) as client:
        # Health remains accessible
        assert client.get("/api/v1/health").status_code == 200

        # Protected endpoints require Bearer token
        assert client.get("/api/v1/workspaces").status_code == 401
        assert (
            client.get(
                "/api/v1/workspaces",
                headers={"Authorization": "Bearer wrong"},
            ).status_code
            == 401
        )
        assert (
            client.get(
                "/api/v1/workspaces",
                headers={"Authorization": "Bearer secret-123"},
            ).status_code
            == 200
        )
