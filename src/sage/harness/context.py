"""Context assembly within model context-window budgets."""

from __future__ import annotations

from sage.agents.base import AgentContext
from sage.domain.entities import AgentArtifact, AnalysisRun, Project, SourceChunk
from sage.domain.enums import AnalysisStage
from sage.storage.repositories import (
    AgentArtifactRepository,
    ApprovalRepository,
    ProjectRepository,
    SourceRepository,
)


class ContextBuilder:
    """Builds bounded AgentContext from project sources and prior artifacts."""

    def __init__(
        self,
        projects: ProjectRepository,
        sources: SourceRepository,
        artifacts: AgentArtifactRepository,
        approvals: ApprovalRepository,
    ) -> None:
        self._projects = projects
        self._sources = sources
        self._artifacts = artifacts
        self._approvals = approvals

    def build(self, run: AnalysisRun, context_window: int) -> AgentContext:
        project: Project | None = self._projects.get(run.project_id)
        if project is None:
            raise ValueError(f"Project not found for run {run.id}: {run.project_id}")

        all_sources = self._sources.list_by_project(project.id)
        # Reserve ~45% of context_window for system prompt, schemas, input artifacts, and output
        chunk_budget = max(512, int(context_window * 0.55))

        selected_chunks: list[SourceChunk] = []
        used_tokens = 0
        for src in all_sources:
            for chunk in self._sources.list_chunks(src.id):
                est = max(1, chunk.token_estimate)
                if used_tokens + est > chunk_budget:
                    break
                selected_chunks.append(chunk)
                used_tokens += est

        input_artifacts: list[AgentArtifact] = []
        clarification_answers: dict[str, str] = {}
        reviewer_notes: str | None = None

        prior_stages: list[AnalysisStage] = []
        if run.current_stage == AnalysisStage.SOLUTION_DESIGN:
            prior_stages = [AnalysisStage.PROBLEM_ANALYSIS]
        elif run.current_stage == AnalysisStage.IMPLEMENTATION_PLAN:
            prior_stages = [AnalysisStage.PROBLEM_ANALYSIS, AnalysisStage.SOLUTION_DESIGN]

        for stage in prior_stages:
            art = self._artifacts.get_latest_for_run_stage(run.id, stage)
            if art is not None:
                input_artifacts.append(art)
                for app in self._approvals.list_by_artifact(art.id):
                    clarification_answers.update(app.clarification_answers)
                    if app.reviewer_notes:
                        reviewer_notes = app.reviewer_notes

        # Also pull any revision_requested notes/answers from the current stage's prior artifact
        current_prior = self._artifacts.get_latest_for_run_stage(run.id, run.current_stage)
        if current_prior is not None:
            for app in self._approvals.list_by_artifact(current_prior.id):
                clarification_answers.update(app.clarification_answers)
                if app.reviewer_notes:
                    reviewer_notes = app.reviewer_notes

        return AgentContext(
            run=run,
            project=project,
            sources=all_sources,
            chunks=selected_chunks,
            input_artifacts=input_artifacts,
            clarification_answers=clarification_answers,
            reviewer_notes=reviewer_notes,
        )
