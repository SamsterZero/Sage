"""Unit and workflow tests for multi-provider adapters, capabilities, and agent assignment."""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest

from sage.agents.registry import default_agents
from sage.core.config import Settings
from sage.core.exceptions import ProviderError
from sage.core.security import SecretResolver, new_id, utc_now_iso
from sage.domain.entities import ModelConfiguration
from sage.domain.enums import (
    AgentName,
    AnalysisStage,
    ExecutionStatus,
    ProviderErrorKind,
    ProviderType,
    RunStatus,
    RuntimeMode,
)
from sage.providers.base import LLMMessage, LLMRequest
from sage.providers.registry import create_provider
from sage.services.model_service import ModelService
from sage.storage.postgres.connection import PostgresDatabaseManager
from sage.storage.postgres.repos import (
    PostgresAgentModelAssignmentRepository,
    PostgresModelConfigRepository,
    PostgresProjectRepository,
    PostgresWorkspaceRepository,
)
from sage.storage.postgres.workflow_repos import (
    PostgresAgentExecutionRepository,
    PostgresAnalysisRunRepository,
)
from sage.worker.main import SageWorker


def _require_pg(postgres_test_url: str | None) -> None:
    if not postgres_test_url:
        pytest.fail("Requires PostgreSQL (testcontainers or SAGE_TEST_DATABASE_URL)")


class _InMemorySecrets(SecretResolver):
    def __init__(self) -> None:
        super().__init__()
        self._store: dict[str, str] = {}

    def resolve(self, secret_ref: str | None) -> str | None:
        if not secret_ref:
            return None
        return self._store.get(secret_ref)

    def set_local_secret(self, secret_ref: str, secret_value: str) -> None:
        self._store[secret_ref] = secret_value

    def delete_local_secret(self, secret_ref: str) -> None:
        self._store.pop(secret_ref, None)


def _cfg(
    provider_type: ProviderType,
    *,
    endpoint: str,
    model_identifier: str,
    secret_ref: str | None = None,
) -> ModelConfiguration:
    ts = utc_now_iso()
    return ModelConfiguration(
        id=new_id(),
        name=f"{provider_type.value}-cfg",
        provider_type=provider_type,
        runtime_mode=RuntimeMode.EXTERNAL,
        endpoint=endpoint,
        model_identifier=model_identifier,
        context_window=8192,
        secret_ref=secret_ref,
        has_api_key=bool(secret_ref),
        created_at=ts,
        updated_at=ts,
    )


@pytest.mark.parametrize(
    "ptype",
    [
        ProviderType.LLAMACPP,
        ProviderType.LMSTUDIO,
        ProviderType.VLLM,
        ProviderType.OPENAI,
        ProviderType.OPENAI_COMPATIBLE,
    ],
)
def test_openai_compatible_variants_discover_health_and_generate(ptype: ProviderType) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={"data": [{"id": "local-model-1"}, {"id": "gpt-4o-mini"}]},
                request=request,
            )
        if request.url.path.endswith("/chat/completions"):
            if ptype == ProviderType.OPENAI:
                assert request.headers.get("Authorization") == "Bearer sk-test"
            return httpx.Response(
                200,
                json={
                    "model": "local-model-1",
                    "choices": [{"message": {"content": '{"ok": true}'}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 6},
                },
                request=request,
            )
        return httpx.Response(404, request=request)

    secrets = _InMemorySecrets()
    secrets.set_local_secret("api_key_ref", "sk-test")
    cfg = _cfg(
        ptype,
        endpoint="http://localhost:8080",
        model_identifier="local-model-1",
        secret_ref="api_key_ref",
    )
    provider = create_provider(cfg, transport=httpx.MockTransport(handler), secret_resolver=secrets)
    health = provider.health_check()
    assert health.healthy is True
    assert "local-model-1" in health.available_models

    resp = provider.generate(
        LLMRequest(messages=[LLMMessage(role="user", content="hi")], force_json=True)
    )
    assert resp.content == '{"ok": true}'
    assert resp.prompt_tokens == 12

    with pytest.raises(ProviderError) as exc_info:
        provider.pull_model("local-model-1")
    assert exc_info.value.error_kind == ProviderErrorKind.UNSUPPORTED_CAPABILITY.value
    assert exc_info.value.retryable is False


def test_anthropic_and_gemini_adapters() -> None:
    def anthropic_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("x-api-key") == "ant-key"
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "claude-3-5-sonnet-latest"}]})
        if request.url.path == "/v1/messages":
            return httpx.Response(
                200,
                json={
                    "model": "claude-3-5-sonnet-latest",
                    "content": [{"type": "text", "text": '{"summary": "done"}'}],
                    "usage": {"input_tokens": 20, "output_tokens": 10},
                },
            )
        return httpx.Response(404)

    secrets = _InMemorySecrets()
    secrets.set_local_secret("ant_ref", "ant-key")
    secrets.set_local_secret("gem_ref", "gem-key")

    ant_cfg = _cfg(
        ProviderType.ANTHROPIC,
        endpoint="https://api.anthropic.com",
        model_identifier="claude-3-5-sonnet-latest",
        secret_ref="ant_ref",
    )
    ant = create_provider(
        ant_cfg, transport=httpx.MockTransport(anthropic_handler), secret_resolver=secrets
    )
    assert ant.health_check().healthy is True
    ant_resp = ant.generate(LLMRequest(messages=[LLMMessage(role="user", content="analyze")]))
    assert ant_resp.content == '{"summary": "done"}'

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("x-goog-api-key") == "gem-key"
        if request.url.path == "/v1beta/models":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "models/gemini-2.5-flash",
                            "supportedGenerationMethods": ["generateContent"],
                        }
                    ]
                },
            )
        if request.url.path == "/v1beta/models/gemini-2.5-flash:generateContent":
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": '{"ok": 1}'}]}, "finishReason": "STOP"}
                    ],
                    "usageMetadata": {"promptTokenCount": 15, "candidatesTokenCount": 5},
                },
            )
        return httpx.Response(404)

    gem_cfg = _cfg(
        ProviderType.GEMINI,
        endpoint="https://generativelanguage.googleapis.com",
        model_identifier="gemini-2.5-flash",
        secret_ref="gem_ref",
    )
    gem = create_provider(
        gem_cfg, transport=httpx.MockTransport(gemini_handler), secret_resolver=secrets
    )
    assert gem.health_check().healthy is True
    gem_resp = gem.generate(
        LLMRequest(messages=[LLMMessage(role="user", content="analyze")], force_json=True)
    )
    assert gem_resp.content == '{"ok": 1}'


@pytest.mark.postgres
def test_auth_and_connection_errors_do_not_retry_in_harness(
    tmp_path: Path, postgres_test_url: str | None
) -> None:
    _require_pg(postgres_test_url)
    db = PostgresDatabaseManager(os.environ["SAGE_TEST_DATABASE_URL"])
    db.migrate()
    db.seed_defaults(Settings(data_dir=tmp_path, database_url=os.environ["SAGE_TEST_DATABASE_URL"]))

    ws = PostgresWorkspaceRepository(db).list_all()[0]
    from sage.domain.entities import AnalysisRun, Project

    ts = utc_now_iso()
    project = PostgresProjectRepository(db).create(
        Project(
            id=new_id(), workspace_id=ws.id, name="Auth Fail Test", created_at=ts, updated_at=ts
        )
    )
    run = PostgresAnalysisRunRepository(db).create(
        AnalysisRun(
            id=new_id(),
            project_id=project.id,
            status=RunStatus.QUEUED,
            current_stage=AnalysisStage.PROBLEM_ANALYSIS,
            created_at=ts,
            updated_at=ts,
        )
    )

    calls = 0

    def unauthorized_handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"error": "invalid key"}, request=request)

    secrets = _InMemorySecrets()
    secrets.set_local_secret("bad_key", "wrong")
    openai_cfg = PostgresModelConfigRepository(db).create(
        _cfg(
            ProviderType.OPENAI,
            endpoint="https://api.openai.com",
            model_identifier="gpt-4o-mini",
            secret_ref="bad_key",
        ).model_copy(update={"is_default": True})
    )

    worker = SageWorker(
        db,
        default_agents(),
        provider_factory=lambda c: create_provider(
            c, transport=httpx.MockTransport(unauthorized_handler), secret_resolver=secrets
        ),
        max_attempts=3,
    )
    assert worker.run_once() is True
    assert calls == 1  # Non-retryable auth failure must not retry 3 times
    updated_run = PostgresAnalysisRunRepository(db).get(run.id)
    assert updated_run is not None
    assert updated_run.status == RunStatus.FAILED
    assert "authentication" in (updated_run.error_message or "")

    execs = PostgresAgentExecutionRepository(db).list_by_run(run.id)
    assert len(execs) == 1
    assert execs[0].status == ExecutionStatus.FAILED
    assert openai_cfg.id


@pytest.mark.postgres
def test_model_service_secret_redaction_and_agent_assignments(
    tmp_path: Path, postgres_test_url: str | None
) -> None:
    _require_pg(postgres_test_url)
    db = PostgresDatabaseManager(os.environ["SAGE_TEST_DATABASE_URL"])
    db.migrate()
    db.seed_defaults(Settings(data_dir=tmp_path, database_url=os.environ["SAGE_TEST_DATABASE_URL"]))

    secrets = _InMemorySecrets()
    svc = ModelService(
        PostgresModelConfigRepository(db),
        secret_resolver=secrets,
        assignments_repo=PostgresAgentModelAssignmentRepository(db),
    )

    created = svc.create(
        name="OpenAI Primary",
        provider_type=ProviderType.OPENAI,
        runtime_mode=RuntimeMode.EXTERNAL,
        endpoint=None,
        model_identifier="gpt-4o-mini",
        api_key="sk-super-secret-value",
    )
    assert created.has_api_key is True
    assert created.secret_ref is not None
    dumped = json.dumps(created.model_dump(mode="json"))
    assert "sk-super-secret-value" not in dumped

    assignment = svc.set_agent_assignment(AgentName.SOLUTION_ARCHITECT, created.id)
    assert assignment.model_config_id == created.id
    assert len(svc.list_agent_assignments()) == 1

    updated = svc.update(created.id, clear_api_key=True)
    assert updated.has_api_key is False
    assert updated.secret_ref is None
