"""Integration tests for analysis runs, artifact revisions, and approval gates."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from sage.agents.base import AgentContext, BaseAgent
from sage.api.app import create_app
from sage.core.config import Settings
from sage.domain.contracts import ProblemBrief, SolutionCategory, SolutionDesign, SolutionOption
from sage.domain.enums import AgentName, AnalysisStage, ArtifactType
from sage.providers.base import LLMMessage, LLMRequest, LLMResponse, ModelHealth
from sage.worker.main import SageWorker


class _SimpleAgent:
    def __init__(
        self,
        agent_name: AgentName,
        stage: AnalysisStage,
        artifact_type: ArtifactType,
        output_model: type[ProblemBrief] | type[SolutionDesign],
    ) -> None:
        self.agent_name = agent_name
        self.stage = stage
        self.artifact_type = artifact_type
        self.output_model = output_model

    def build_request(self, context: AgentContext) -> LLMRequest:
        return LLMRequest(messages=[LLMMessage(role="user", content=context.project.name)])


class _FakeProvider:
    def __init__(self, payloads: list[str]) -> None:
        self._payloads = list(payloads)

    def health_check(self) -> ModelHealth:
        raise NotImplementedError

    def list_models(self) -> list[str]:
        return []

    def pull_model(self, model_identifier: str) -> ModelHealth:
        raise NotImplementedError

    def generate(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(content=self._payloads.pop(0), model_identifier="qwen3:4b")


def test_analysis_approval_revision_and_rollback_api(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        ws_id = client.get("/api/v1/workspaces").json()[0]["id"]
        proj_id = client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={"name": "Ops Automation"},
        ).json()["id"]

        client.post(
            f"/api/v1/projects/{proj_id}/sources/manual",
            json={"name": "Problem", "content": "Manual invoice reconciliation is slow."},
        )

        # Start analysis run
        run_resp = client.post(
            f"/api/v1/projects/{proj_id}/analyses",
            json={"auto_advance": False},
        )
        assert run_resp.status_code == 201
        run_id = run_resp.json()["id"]
        assert run_resp.json()["status"] == "queued"

        brief_json = ProblemBrief(
            executive_summary="Initial summary",
            current_situation="Manual process",
        ).model_dump_json()
        design_json = SolutionDesign(
            recommended_approach=SolutionOption(
                id="opt-1",
                name="Workflow Automation",
                category=SolutionCategory.AUTOMATION,
                summary="Automate CSV sync",
            ),
            justification="Low cost",
        ).model_dump_json()

        provider = _FakeProvider([brief_json, design_json])
        agents: dict[AnalysisStage, BaseAgent] = {
            AnalysisStage.PROBLEM_ANALYSIS: _SimpleAgent(
                AgentName.PROBLEM_ANALYST,
                AnalysisStage.PROBLEM_ANALYSIS,
                ArtifactType.PROBLEM_BRIEF,
                ProblemBrief,
            ),
            AnalysisStage.SOLUTION_DESIGN: _SimpleAgent(
                AgentName.SOLUTION_ARCHITECT,
                AnalysisStage.SOLUTION_DESIGN,
                ArtifactType.SOLUTION_DESIGN,
                SolutionDesign,
            ),
        }
        worker = SageWorker(app.state.db, agents=agents, provider_factory=lambda _: provider)
        assert worker.run_once() is True

        # Run is awaiting approval with 1 artifact and 1 pending approval
        assert client.get(f"/api/v1/analyses/{run_id}").json()["status"] == "awaiting_approval"
        artifacts = client.get(f"/api/v1/analyses/{run_id}/artifacts").json()
        assert len(artifacts) == 1
        art1_id = artifacts[0]["id"]

        # User revises artifact -> v2 created, v1 superseded, pending approval moved to v2
        rev_content = dict(artifacts[0]["content"])
        rev_content["executive_summary"] = "User-edited summary"
        rev_resp = client.post(
            f"/api/v1/artifacts/{art1_id}/revise",
            json={"content": rev_content},
        )
        assert rev_resp.status_code == 200
        assert rev_resp.json()["version"] == 2
        assert rev_resp.json()["parent_artifact_id"] == art1_id

        approvals = client.get(f"/api/v1/analyses/{run_id}/approvals").json()
        assert len(approvals) == 2
        assert approvals[0]["status"] == "superseded"
        assert approvals[1]["status"] == "pending"

        # Approve v2 -> advances run to solution_design (queued)
        decide_resp = client.post(
            f"/api/v1/approvals/{approvals[1]['id']}/decide",
            json={"decision": "approved", "reviewer_notes": "Looks good"},
        )
        assert decide_resp.status_code == 200
        assert decide_resp.json()["status"] == "approved"

        run_after = client.get(f"/api/v1/analyses/{run_id}").json()
        assert run_after["status"] == "queued"
        assert run_after["current_stage"] == "solution_design"

        # Worker executes solution_design
        assert worker.run_once() is True
        assert client.get(f"/api/v1/analyses/{run_id}").json()["status"] == "awaiting_approval"

        # Rollback to problem_analysis -> supersedes pending approval and re-queues
        rb_resp = client.post(
            f"/api/v1/analyses/{run_id}/rollback",
            json={"target_stage": "problem_analysis"},
        )
        assert rb_resp.status_code == 200
        assert rb_resp.json()["status"] == "queued"
        assert rb_resp.json()["current_stage"] == "problem_analysis"

        # Cancel run
        cancel_resp = client.post(f"/api/v1/analyses/{run_id}/cancel")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == "cancelled"

        # SSE stream returns 404 for unknown run and emits snapshot for existing run
        missing_stream = client.get("/api/v1/analyses/00000000-0000-0000-0000-000000000000/stream")
        assert missing_stream.status_code == 404

        stream_resp = client.get(f"/api/v1/analyses/{run_id}/stream")
        assert stream_resp.status_code == 200
        assert stream_resp.headers["content-type"].startswith("text/event-stream")
        assert stream_resp.headers.get("x-accel-buffering") == "no"
        data_lines = [
            line[5:].strip() for line in stream_resp.text.splitlines() if line.startswith("data:")
        ]
        assert len(data_lines) == 1
        snap = json.loads(data_lines[0])
        assert snap["run"]["id"] == run_id
        assert snap["run"]["status"] == "cancelled"
        assert len(snap["artifacts"]) == 3
        assert len(snap["approvals"]) == 3
