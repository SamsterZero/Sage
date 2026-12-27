"""End-to-end integration test for the full 3-agent sequential workflow with approval gates."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from sage.agents.registry import default_agents
from sage.api.app import create_app
from sage.core.config import Settings
from sage.domain.contracts import (
    ImplementationPhase,
    ImplementationPlan,
    ImplementationTask,
    ProblemBrief,
    SolutionCategory,
    SolutionDesign,
    SolutionOption,
    SourceReference,
)
from sage.providers.base import LLMRequest, LLMResponse, ModelHealth
from sage.worker.main import SageWorker


class _SequentialScriptedProvider:
    def __init__(self, payloads: list[str]) -> None:
        self._payloads = list(payloads)

    def health_check(self) -> ModelHealth:
        raise NotImplementedError

    def list_models(self) -> list[str]:
        return []

    def pull_model(self, model_identifier: str) -> ModelHealth:
        raise NotImplementedError

    def generate(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(
            content=self._payloads.pop(0),
            model_identifier="qwen3:4b",
            prompt_tokens=100,
            completion_tokens=50,
            duration_ms=120,
        )


def test_full_three_agent_sequential_flow_with_approvals(tmp_path: Path) -> None:
    app = create_app(Settings(data_dir=tmp_path))
    with TestClient(app) as client:
        ws_id = client.get("/api/v1/workspaces").json()[0]["id"]
        proj_id = client.post(
            f"/api/v1/workspaces/{ws_id}/projects",
            json={"name": "Invoice Automation"},
        ).json()["id"]

        ingest = client.post(
            f"/api/v1/projects/{proj_id}/sources/manual",
            json={
                "name": "Intake",
                "content": "Manual invoice reconciliation takes 12 hours/week.",
            },
        )
        assert ingest.status_code == 201
        src_id = ingest.json()["source"]["id"]
        chunk_id = client.get(f"/api/v1/sources/{src_id}/chunks").json()[0]["id"]

        ref = SourceReference(
            source_id=src_id,
            chunk_id=chunk_id,
            source_name="Intake",
            location='{"section": "manual_input"}',
            excerpt="Manual invoice reconciliation takes 12 hours/week.",
        )

        brief = ProblemBrief(
            executive_summary="Reduce 12h/week manual invoice reconciliation.",
            business_objectives=["Cut reconciliation time by 80%"],
            current_situation="Finance reconciles CSVs manually.",
            identified_problems=["12 hours/week manual effort"],
            open_questions=["What accounting ERP is in use?"],
            source_references=[ref],
        )
        design = SolutionDesign(
            recommended_approach=SolutionOption(
                id="opt-1",
                name="Off-the-shelf AP Automation SaaS",
                category=SolutionCategory.SAAS_PRODUCT,
                summary="Use native ERP-connected SaaS instead of custom software.",
            ),
            alternative_approaches=[
                SolutionOption(
                    id="opt-2",
                    name="Custom Python ETL",
                    category=SolutionCategory.CUSTOM_SOFTWARE,
                    summary="Build custom ingestion pipeline.",
                )
            ],
            justification="Lower cost and faster deployment than custom software.",
            source_references=[ref],
        )
        plan = ImplementationPlan(
            objectives=["Deploy AP Automation SaaS"],
            phases=[
                ImplementationPhase(
                    id="ph-1",
                    name="Pilot",
                    objective="Connect sandbox ERP",
                    deliverables=["Configured connector"],
                )
            ],
            tasks=[
                ImplementationTask(
                    id="t-1",
                    phase_id="ph-1",
                    title="Enable ERP API key",
                    description="Provision read/write accounting API credentials.",
                    acceptance_criteria=["Test invoice syncs cleanly"],
                )
            ],
            estimates_and_confidence="1-2 weeks (medium confidence)",
            source_references=[ref],
        )

        provider = _SequentialScriptedProvider(
            [brief.model_dump_json(), design.model_dump_json(), plan.model_dump_json()]
        )
        worker = SageWorker(
            app.state.db,
            agents=default_agents(),
            provider_factory=lambda _: provider,
        )

        run_id = client.post(
            f"/api/v1/projects/{proj_id}/analyses",
            json={"auto_advance": False},
        ).json()["id"]

        # Stage 1: Problem Analyst -> awaiting_approval -> approve with clarification answer
        assert worker.run_once() is True
        approvals = client.get(f"/api/v1/analyses/{run_id}/approvals").json()
        assert len(approvals) == 1
        assert (
            client.post(
                f"/api/v1/approvals/{approvals[0]['id']}/decide",
                json={
                    "decision": "approved",
                    "clarification_answers": {"What accounting ERP is in use?": "QuickBooks"},
                },
            ).status_code
            == 200
        )

        # Stage 2: Solution Architect -> awaiting_approval -> approve
        assert worker.run_once() is True
        approvals = client.get(f"/api/v1/analyses/{run_id}/approvals").json()
        assert len(approvals) == 2
        assert (
            client.post(
                f"/api/v1/approvals/{approvals[1]['id']}/decide",
                json={"decision": "approved", "reviewer_notes": "SaaS approach approved"},
            ).status_code
            == 200
        )

        # Stage 3: Implementation Planner -> awaiting_approval -> approve -> COMPLETED
        assert worker.run_once() is True
        approvals = client.get(f"/api/v1/analyses/{run_id}/approvals").json()
        assert len(approvals) == 3
        assert (
            client.post(
                f"/api/v1/approvals/{approvals[2]['id']}/decide",
                json={"decision": "approved"},
            ).status_code
            == 200
        )

        final_run = client.get(f"/api/v1/analyses/{run_id}").json()
        assert final_run["status"] == "completed"
        assert final_run["current_stage"] == "final_review"

        artifacts = client.get(f"/api/v1/analyses/{run_id}/artifacts").json()
        assert len(artifacts) == 3
        assert artifacts[0]["content"]["source_references"][0]["chunk_id"] == chunk_id
        assert artifacts[1]["content"]["recommended_approach"]["category"] == "saas_product"
