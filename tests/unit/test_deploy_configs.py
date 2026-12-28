"""Validation tests for Phase 8 Podman/OCI containerization artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _parse_final_stage_instructions(containerfile_text: str) -> list[tuple[str, str]]:
    """Parse effective (instruction, args) pairs in the final FROM stage."""
    logical_lines: list[str] = []
    buf = ""
    for raw_line in containerfile_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.endswith("\\"):
            buf += stripped[:-1].rstrip() + " "
        else:
            buf += stripped
            logical_lines.append(buf.strip())
            buf = ""
    if buf.strip():
        logical_lines.append(buf.strip())

    stages: list[list[tuple[str, str]]] = []
    for line in logical_lines:
        parts = line.split(None, 1)
        instr = parts[0].upper()
        args = parts[1] if len(parts) > 1 else ""
        if instr == "FROM":
            stages.append([])
        if stages:
            stages[-1].append((instr, args))
    assert stages, "Containerfile must have at least one FROM stage"
    return stages[-1]


def test_compose_yaml_services_ports_and_profiles() -> None:
    compose_path = ROOT / "deploy" / "compose.yaml"
    assert compose_path.is_file()

    data: dict[str, Any] = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = data["services"]
    assert {"postgres", "sage-api", "sage-worker", "sage-ui", "ollama"} <= set(services.keys())

    # sage-api and sage-worker share the persistent sage_data volume
    assert "sage_data:/data" in services["sage-api"]["volumes"]
    assert "sage_data:/data" in services["sage-worker"]["volumes"]
    assert "sage_data" in data["volumes"]

    # Loopback-only port publishing and no postgres host port exposure
    assert "ports" not in services["postgres"]
    assert all(str(p).startswith("127.0.0.1:") for p in services["sage-api"]["ports"])
    assert all(str(p).startswith("127.0.0.1:") for p in services["sage-ui"]["ports"])
    assert services["ollama"]["ports"] == ["127.0.0.1:11434:11434"]

    # Ollama is optional under the local-ollama profile; api/worker do not hard-depend on it
    assert "local-ollama" in services["ollama"]["profiles"]
    assert "ollama" not in services["sage-api"]["depends_on"]
    assert "ollama" not in services["sage-worker"]["depends_on"]

    # sage-api exposes healthcheck probing SAGE_PORT and does not enable unauth remote access
    api_hc = services["sage-api"]["healthcheck"]
    hc_cmd = " ".join(api_hc["test"])
    assert "/api/v1/health" in hc_cmd
    assert "SAGE_PORT" in hc_cmd
    assert services["sage-api"]["environment"]["SAGE_HOST"] == "0.0.0.0"
    assert services["sage-api"]["environment"].get("SAGE_ALLOW_UNAUTHENTICATED_REMOTE") != "true"


def test_containerfiles_final_stages_and_nginx() -> None:
    api_stage = _parse_final_stage_instructions(
        (ROOT / "deploy" / "Containerfile.api").read_text(encoding="utf-8")
    )
    worker_stage = _parse_final_stage_instructions(
        (ROOT / "deploy" / "Containerfile.worker").read_text(encoding="utf-8")
    )
    ui_stage = _parse_final_stage_instructions(
        (ROOT / "deploy" / "Containerfile.ui").read_text(encoding="utf-8")
    )

    api_users = [args for instr, args in api_stage if instr == "USER"]
    assert api_users and api_users[-1] == "sage"
    api_hcs = [args for instr, args in api_stage if instr == "HEALTHCHECK"]
    assert api_hcs and not api_hcs[-1].upper().startswith("NONE")
    assert "/api/v1/health" in api_hcs[-1]
    assert "SAGE_PORT" in api_hcs[-1]

    worker_users = [args for instr, args in worker_stage if instr == "USER"]
    assert worker_users and worker_users[-1] == "sage"

    ui_from = [args for instr, args in ui_stage if instr == "FROM"]
    assert ui_from and "nginx-unprivileged" in ui_from[0]
    ui_hcs = [args for instr, args in ui_stage if instr == "HEALTHCHECK"]
    assert ui_hcs and not ui_hcs[-1].upper().startswith("NONE")
    assert (ROOT / "deploy" / "nginx-resolver.sh").is_file()

    nginx_conf = (ROOT / "deploy" / "nginx.conf").read_text(encoding="utf-8")
    assert "include /tmp/nginx-resolver.conf;" in nginx_conf
    assert "set $sage_api_upstream http://sage-api:8000;" in nginx_conf
    assert "proxy_pass $sage_api_upstream;" in nginx_conf
    assert "try_files $uri $uri/ /index.html;" in nginx_conf

    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    active_env_lines = [
        line.strip()
        for line in env_example.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert not any(
        line.startswith("SAGE_OLLAMA_ENDPOINT=http://localhost") for line in active_env_lines
    )
    assert "SAGE_ALLOW_UNAUTHENTICATED_REMOTE=false" in active_env_lines
    assert (ROOT / ".dockerignore").is_file()
    containerignore = (ROOT / ".containerignore").read_text(encoding="utf-8")
    assert ".venv/" in containerignore
    assert "frontend/node_modules/" in containerignore
