"""Validation tests for Phase 8 Podman/OCI containerization artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_compose_yaml_services_and_volumes() -> None:
    compose_path = ROOT / "deploy" / "compose.yaml"
    assert compose_path.is_file()

    data: dict[str, Any] = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = data["services"]
    assert {"sage-api", "sage-worker", "sage-ui", "ollama"} <= set(services.keys())

    # sage-api and sage-worker share the persistent sage_data volume
    assert "sage_data:/data" in services["sage-api"]["volumes"]
    assert "sage_data:/data" in services["sage-worker"]["volumes"]
    assert "sage_data" in data["volumes"]

    # sage-api exposes healthcheck and non-loopback host inside container
    assert "healthcheck" in services["sage-api"]
    assert services["sage-api"]["environment"]["SAGE_HOST"] == "0.0.0.0"

    # ollama starts with the default Compose stack and binds loopback only
    assert "127.0.0.1:11434:11434" in services["ollama"]["ports"]
    assert services["sage-api"]["environment"]["SAGE_OLLAMA_ENDPOINT"] == "http://ollama:11434"


def test_containerfiles_nginx_and_env_example() -> None:
    api_cf = (ROOT / "deploy" / "Containerfile.api").read_text(encoding="utf-8")
    worker_cf = (ROOT / "deploy" / "Containerfile.worker").read_text(encoding="utf-8")
    ui_cf = (ROOT / "deploy" / "Containerfile.ui").read_text(encoding="utf-8")
    nginx_conf = (ROOT / "deploy" / "nginx.conf").read_text(encoding="utf-8")
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    containerignore = (ROOT / ".containerignore").read_text(encoding="utf-8")

    assert "USER sage" in api_cf
    assert "HEALTHCHECK" in api_cf
    assert "sage.api.app:create_app" in api_cf
    assert (ROOT / ".dockerignore").is_file()

    assert "USER sage" in worker_cf
    assert "sage.worker.main" in worker_cf

    assert "bun run build" in ui_cf
    assert "nginx-unprivileged" in ui_cf

    assert "proxy_pass http://sage-api:8000/api/;" in nginx_conf
    assert "try_files $uri $uri/ /index.html;" in nginx_conf

    assert "SAGE_ENV=" in env_example
    assert "SAGE_API_KEY=" in env_example
    assert "SAGE_ALLOWED_MODEL_HOSTS=" in env_example

    assert ".venv/" in containerignore
    assert "frontend/node_modules/" in containerignore
