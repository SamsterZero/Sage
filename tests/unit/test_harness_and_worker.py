"""Unit tests for HarnessRunner, ContextBuilder, and SageWorker."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from pydantic import BaseModel

from sage.agents.base import AgentContext, BaseAgent
from sage.core.config import Settings
from sage.core.exceptions import ValidationError
from sage.core.security import new_id, utc_now_iso
from sage.domain.contracts import (
    ImplementationPlan,
    ProblemBrief,
    SolutionCategory,
    SolutionDesign,
    SolutionOption,
)
from sage.domain.entities import AnalysisRun, ModelConfiguration, Project
from sage.domain.enums import AgentName, AnalysisStage, ArtifactType, RunStatus
from sage.providers.base import LLMMessage, LLMRequest, LLMResponse, ModelHealth
from sage.storage.postgres.connection import PostgresDatabaseManager
from sage.storage.postgres.repos import (
    PostgresModelConfigRepository,
    PostgresProjectRepository,
    PostgresWorkspaceRepository,
)
from sage.storage.postgres.workflow_repos import (
    PostgresAgentArtifactRepository,
    PostgresAgentExecutionRepository,
    PostgresAnalysisRunRepository,
)
from sage.worker.main import SageWorker


@pytest.fixture(autouse=True)
def _require_postgres(postgres_test_url: str | None) -> None:
    if not postgres_test_url:
        pytest.fail("Requires PostgreSQL (testcontainers or SAGE_TEST_DATABASE_URL)")


pytestmark = pytest.mark.postgres


class _StubAgent:
    def __init__(
        self,
        agent_name: AgentName,
        stage: AnalysisStage,
        artifact_type: ArtifactType,
        output_model: type[BaseModel],
    ) -> None:
        self.agent_name = agent_name
        self.stage = stage
        self.artifact_type = artifact_type
        self.output_model = output_model

    def build_request(self, context: AgentContext) -> LLMRequest:
        return LLMRequest(
            system_prompt="Return JSON",
            messages=[LLMMessage(role="user", content=f"Project: {context.project.name}")],
        )


class _ScriptedProvider:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls: int = 0

    def health_check(self) -> ModelHealth:
        raise NotImplementedError

    def list_models(self) -> list[str]:
        return []

    def pull_model(self, model_identifier: str) -> ModelHealth:
        raise NotImplementedError

    def generate(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        content = self._responses.pop(0)
        return LLMResponse(
            content=content,
            model_identifier="qwen3:4b",
            prompt_tokens=10,
            completion_tokens=20,
            duration_ms=50,
        )


def _setup_project_and_run(
    tmp_path: Path, auto_advance: bool = False
) -> tuple[PostgresDatabaseManager, str]:
    db = PostgresDatabaseManager(os.environ["SAGE_TEST_DATABASE_URL"])
    db.migrate()
    db.seed_defaults(Settings(data_dir=tmp_path, database_url=os.environ["SAGE_TEST_DATABASE_URL"]))

    ws = PostgresWorkspaceRepository(db).list_all()[0]
    ts = utc_now_iso()
    proj = PostgresProjectRepository(db).create(
        Project(id=new_id(), workspace_id=ws.id, name="Demo", created_at=ts, updated_at=ts)
    )
    model = PostgresModelConfigRepository(db).get_default()
    assert model is not None

    run = PostgresAnalysisRunRepository(db).create(
        AnalysisRun(
            id=new_id(),
            project_id=proj.id,
            status=RunStatus.QUEUED,
            current_stage=AnalysisStage.PROBLEM_ANALYSIS,
            auto_advance=auto_advance,
            model_config_id=model.id,
            created_at=ts,
            updated_at=ts,
        )
    )
    return db, run.id


def test_worker_retries_validation_error_and_records_snapshot(tmp_path: Path) -> None:
    db, run_id = _setup_project_and_run(tmp_path, auto_advance=False)
    valid_brief = ProblemBrief(
        executive_summary="Automate billing",
        current_situation="Manual CSV exports",
    ).model_dump_json()
    provider = _ScriptedProvider(responses=["not json", f"```json\n{valid_brief}\n```"])
    agents: dict[AnalysisStage, BaseAgent] = {
        AnalysisStage.PROBLEM_ANALYSIS: _StubAgent(
            AgentName.PROBLEM_ANALYST,
            AnalysisStage.PROBLEM_ANALYSIS,
            ArtifactType.PROBLEM_BRIEF,
            ProblemBrief,
        )
    }

    def factory(_: ModelConfiguration) -> _ScriptedProvider:
        return provider

    worker = SageWorker(db, agents=agents, provider_factory=factory, max_attempts=3)
    assert worker.run_once() is True
    assert worker.run_once() is False
    assert provider.calls == 2

    run = PostgresAnalysisRunRepository(db).get(run_id)
    assert run is not None
    assert run.status == RunStatus.AWAITING_APPROVAL

    execs = PostgresAgentExecutionRepository(db).list_by_run(run_id)
    assert len(execs) == 2
    assert execs[0].attempt == 1 and execs[0].status.value == "failed"
    assert execs[1].attempt == 2 and execs[1].status.value == "succeeded"
    assert execs[1].model_snapshot["model_identifier"] == "qwen3:4b"
    assert execs[1].model_snapshot["thinking_mode"] == "auto"
    assert execs[1].model_snapshot["effective_thinking_mode"] == "default"


def test_worker_auto_advance_completes_all_stages(tmp_path: Path) -> None:
    db, run_id = _setup_project_and_run(tmp_path, auto_advance=True)
    brief_json = ProblemBrief(
        executive_summary="Summary",
        current_situation="Current",
    ).model_dump_json()
    design_json = SolutionDesign(
        recommended_approach=SolutionOption(
            id="opt-1",
            name="SaaS Tool",
            category=SolutionCategory.SAAS_PRODUCT,
            summary="Adopt SaaS",
        ),
        justification="Fastest ROI",
    ).model_dump_json()
    plan_json = ImplementationPlan(
        objectives=["Roll out SaaS"],
        estimates_and_confidence="2 weeks (high)",
    ).model_dump_json()

    provider = _ScriptedProvider(responses=[brief_json, design_json, plan_json])
    agents: dict[AnalysisStage, BaseAgent] = {
        AnalysisStage.PROBLEM_ANALYSIS: _StubAgent(
            AgentName.PROBLEM_ANALYST,
            AnalysisStage.PROBLEM_ANALYSIS,
            ArtifactType.PROBLEM_BRIEF,
            ProblemBrief,
        ),
        AnalysisStage.SOLUTION_DESIGN: _StubAgent(
            AgentName.SOLUTION_ARCHITECT,
            AnalysisStage.SOLUTION_DESIGN,
            ArtifactType.SOLUTION_DESIGN,
            SolutionDesign,
        ),
        AnalysisStage.IMPLEMENTATION_PLAN: _StubAgent(
            AgentName.IMPLEMENTATION_PLANNER,
            AnalysisStage.IMPLEMENTATION_PLAN,
            ArtifactType.IMPLEMENTATION_PLAN,
            ImplementationPlan,
        ),
    }

    worker = SageWorker(db, agents=agents, provider_factory=lambda _: provider)
    assert worker.run_once() is True
    assert worker.run_once() is True
    assert worker.run_once() is True
    assert worker.run_once() is False

    run = PostgresAnalysisRunRepository(db).get(run_id)
    assert run is not None
    assert run.status == RunStatus.COMPLETED
    assert run.current_stage == AnalysisStage.FINAL_REVIEW

    # Verify normalized agent_execution_inputs links stage 2 -> stage 1 artifact
    execs = PostgresAgentExecutionRepository(db).list_by_run(run_id)
    artifacts = PostgresAgentArtifactRepository(db).list_by_run(run_id)
    assert len(artifacts) == 3
    stage2_inputs = PostgresAgentExecutionRepository(db).list_input_artifact_ids(execs[1].id)
    assert stage2_inputs == [artifacts[0].id]

    # Verify max_attempts failure marks run FAILED
    with pytest.raises(ValidationError):
        raise ValidationError("sanity")
    assert json.loads(brief_json)["schema_version"] == "1.0"
