"""Unit tests for ProblemAnalyst, SolutionArchitect, and ImplementationPlanner agents."""

from __future__ import annotations

from sage.agents.base import AgentContext
from sage.agents.registry import default_agents
from sage.core.security import utc_now_iso
from sage.domain.entities import (
    AgentArtifact,
    AnalysisRun,
    Project,
    Source,
    SourceChunk,
)
from sage.domain.enums import (
    AnalysisStage,
    ArtifactCreator,
    ArtifactStatus,
    ArtifactType,
    SourceType,
)


def test_three_agents_build_grounded_requests() -> None:
    ts = utc_now_iso()
    run = AnalysisRun(id="run-1", project_id="proj-1", created_at=ts, updated_at=ts)
    project = Project(
        id="proj-1",
        workspace_id="ws-1",
        name="Billing Ops",
        description="Reduce invoice errors",
        created_at=ts,
        updated_at=ts,
    )
    source = Source(
        id="src-1",
        project_id="proj-1",
        name="ops_notes.md",
        source_type=SourceType.MARKDOWN,
        content_hash="abc",
        imported_at=ts,
    )
    chunk = SourceChunk(
        id=42,
        source_id="src-1",
        chunk_index=0,
        content="Finance spends 10 hours/week reconciling CSVs.",
        location={"heading": "Pain Points"},
        token_estimate=10,
    )
    prior_brief = AgentArtifact(
        id="art-1",
        execution_id="exec-1",
        artifact_type=ArtifactType.PROBLEM_BRIEF,
        version=1,
        created_by=ArtifactCreator.AGENT,
        content={"executive_summary": "Manual CSV reconciliation"},
        status=ArtifactStatus.APPROVED,
        created_at=ts,
    )

    agents = default_agents()
    assert set(agents.keys()) == {
        AnalysisStage.PROBLEM_ANALYSIS,
        AnalysisStage.SOLUTION_DESIGN,
        AnalysisStage.IMPLEMENTATION_PLAN,
    }

    ctx = AgentContext(
        run=run,
        project=project,
        sources=[source],
        chunks=[chunk],
        input_artifacts=[prior_brief],
        clarification_answers={"Budget cap?": "Under $500/month"},
        reviewer_notes="Prefer no-code or SaaS if viable.",
    )

    for stage, agent in agents.items():
        req = agent.build_request(ctx)
        assert req.system_prompt is not None
        assert "Never silently invent missing requirements" in req.system_prompt
        assert req.json_schema is not None
        user_prompt = req.messages[0].content
        assert 'source_id="src-1" chunk_id="42" source_name="ops_notes.md"' in user_prompt
        assert "Finance spends 10 hours/week reconciling CSVs." in user_prompt
        assert "Budget cap?: Under $500/month" in user_prompt
        assert "Prefer no-code or SaaS if viable." in user_prompt
        if stage == AnalysisStage.SOLUTION_DESIGN:
            assert "do NOT automatically assume custom software" in req.system_prompt
        if stage == AnalysisStage.IMPLEMENTATION_PLAN:
            assert "insufficient_info" in req.system_prompt
