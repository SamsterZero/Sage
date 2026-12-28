"""Service for analysis run orchestration, artifact revisions, and approval gates."""

from __future__ import annotations

from typing import Any

from sage.core.exceptions import ConflictError, NotFoundError, ValidationError
from sage.core.security import new_id, utc_now_iso
from sage.domain.entities import (
    AgentArtifact,
    AgentExecution,
    AnalysisRun,
    Approval,
    Decision,
)
from sage.domain.enums import (
    AnalysisStage,
    ApprovalStatus,
    ArtifactCreator,
    ArtifactStatus,
    ArtifactType,
    DecisionType,
    RunStatus,
)
from sage.harness.state_machine import is_valid_rollback, next_stage
from sage.storage.repositories import (
    AgentArtifactRepository,
    AgentExecutionRepository,
    AnalysisRunRepository,
    ApprovalRepository,
    DecisionRepository,
    ModelConfigRepository,
    ProjectRepository,
)

_ARTIFACT_DECISION_TYPE: dict[ArtifactType, DecisionType] = {
    ArtifactType.PROBLEM_BRIEF: DecisionType.PROBLEM_BRIEF_APPROVAL,
    ArtifactType.SOLUTION_DESIGN: DecisionType.SOLUTION_SELECTION,
    ArtifactType.IMPLEMENTATION_PLAN: DecisionType.IMPLEMENTATION_PLAN_APPROVAL,
}


class AnalysisService:
    def __init__(
        self,
        projects: ProjectRepository,
        models: ModelConfigRepository,
        runs: AnalysisRunRepository,
        executions: AgentExecutionRepository,
        artifacts: AgentArtifactRepository,
        approvals: ApprovalRepository,
        decisions: DecisionRepository,
    ) -> None:
        self._projects = projects
        self._models = models
        self._runs = runs
        self._executions = executions
        self._artifacts = artifacts
        self._approvals = approvals
        self._decisions = decisions

    def start_run(
        self,
        project_id: str,
        model_config_id: str | None = None,
        auto_advance: bool = False,
    ) -> AnalysisRun:
        if self._projects.get(project_id) is None:
            raise NotFoundError(f"Project not found: {project_id}")

        resolved_model_id = model_config_id
        if resolved_model_id is not None:
            if self._models.get(resolved_model_id) is None:
                raise NotFoundError(f"ModelConfiguration not found: {resolved_model_id}")
        else:
            default_model = self._models.get_default()
            resolved_model_id = default_model.id if default_model else None

        ts = utc_now_iso()
        run = AnalysisRun(
            id=new_id(),
            project_id=project_id,
            status=RunStatus.QUEUED,
            current_stage=AnalysisStage.PROBLEM_ANALYSIS,
            auto_advance=auto_advance,
            model_config_id=resolved_model_id,
            created_at=ts,
            updated_at=ts,
        )
        return self._runs.create(run)

    def get_run(self, run_id: str) -> AnalysisRun:
        run = self._runs.get(run_id)
        if run is None:
            raise NotFoundError(f"AnalysisRun not found: {run_id}")
        return run

    def list_runs(self, project_id: str) -> list[AnalysisRun]:
        if self._projects.get(project_id) is None:
            raise NotFoundError(f"Project not found: {project_id}")
        return self._runs.list_by_project(project_id)

    def list_executions(self, run_id: str) -> list[AgentExecution]:
        self.get_run(run_id)
        return self._executions.list_by_run(run_id)

    def list_artifacts_by_run(self, run_id: str) -> list[AgentArtifact]:
        self.get_run(run_id)
        return self._artifacts.list_by_run(run_id)

    def list_artifacts_by_project(self, project_id: str) -> list[AgentArtifact]:
        if self._projects.get(project_id) is None:
            raise NotFoundError(f"Project not found: {project_id}")
        return self._artifacts.list_by_project(project_id)

    def list_approvals_by_run(self, run_id: str) -> list[Approval]:
        self.get_run(run_id)
        return self._approvals.list_by_run(run_id)

    def get_artifact(self, artifact_id: str) -> AgentArtifact:
        art = self._artifacts.get(artifact_id)
        if art is None:
            raise NotFoundError(f"AgentArtifact not found: {artifact_id}")
        return art

    def cancel_run(self, run_id: str) -> AnalysisRun:
        run = self.get_run(run_id)
        if run.status in {RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.CANCELLED}:
            raise ConflictError(f"Cannot cancel run in status '{run.status.value}'")
        return self._runs.update_state(run.id, RunStatus.CANCELLED, run.current_stage)

    def revise_artifact(
        self,
        artifact_id: str,
        content: dict[str, Any],
    ) -> AgentArtifact:
        existing = self.get_artifact(artifact_id)
        if existing.status == ArtifactStatus.SUPERSEDED:
            raise ConflictError("Cannot revise an already superseded artifact")

        ts = utc_now_iso()
        pending = self._approvals.get_pending_for_artifact(existing.id)
        if pending is not None:
            self._approvals.update_decision(
                pending.id,
                ApprovalStatus.SUPERSEDED,
                reviewer_notes="Superseded by user artifact revision",
                clarification_answers=pending.clarification_answers,
                decided_at=ts,
            )

        self._artifacts.update_status(existing.id, ArtifactStatus.SUPERSEDED)
        new_art = self._artifacts.create_next_version(
            AgentArtifact(
                id=new_id(),
                execution_id=existing.execution_id,
                artifact_type=existing.artifact_type,
                version=1,
                parent_artifact_id=existing.id,
                created_by=ArtifactCreator.USER,
                schema_version=existing.schema_version,
                content=content,
                status=ArtifactStatus.PENDING_APPROVAL,
                created_at=ts,
            )
        )
        self._approvals.create(
            Approval(
                id=new_id(),
                artifact_id=new_art.id,
                status=ApprovalStatus.PENDING,
                created_at=ts,
            )
        )
        return new_art

    def submit_approval(
        self,
        approval_id: str,
        decision: ApprovalStatus,
        reviewer_notes: str | None = None,
        clarification_answers: dict[str, str] | None = None,
    ) -> Approval:
        if decision not in {
            ApprovalStatus.APPROVED,
            ApprovalStatus.REJECTED,
            ApprovalStatus.REVISION_REQUESTED,
        }:
            raise ValidationError(f"Unsupported approval decision: {decision.value}")

        approval = self._approvals.get(approval_id)
        if approval is None:
            raise NotFoundError(f"Approval not found: {approval_id}")

        ts = utc_now_iso()
        updated = self._approvals.update_decision(
            approval_id=approval.id,
            status=decision,
            reviewer_notes=reviewer_notes,
            clarification_answers=clarification_answers or {},
            decided_at=ts,
        )

        artifact = self.get_artifact(approval.artifact_id)
        execution = self._executions.get(artifact.execution_id)
        if execution is None:
            raise NotFoundError(f"AgentExecution not found: {artifact.execution_id}")
        run = self.get_run(execution.run_id)

        if decision == ApprovalStatus.APPROVED:
            self._artifacts.update_status(artifact.id, ArtifactStatus.APPROVED)
            self._decisions.create(
                Decision(
                    id=new_id(),
                    artifact_id=artifact.id,
                    title=f"Approved {artifact.artifact_type.value} v{artifact.version}",
                    decision_type=_ARTIFACT_DECISION_TYPE[artifact.artifact_type],
                    selected_option=str(
                        artifact.content.get("recommended_approach", {}).get("name")
                        if isinstance(artifact.content.get("recommended_approach"), dict)
                        else f"{artifact.artifact_type.value} v{artifact.version}"
                    ),
                    alternatives_considered=[],
                    rationale=reviewer_notes or "Approved by human reviewer",
                    created_at=ts,
                )
            )
            nxt = next_stage(execution.stage)
            if nxt is None or nxt == AnalysisStage.FINAL_REVIEW:
                self._runs.update_state(run.id, RunStatus.COMPLETED, AnalysisStage.FINAL_REVIEW)
            else:
                self._runs.update_state(run.id, RunStatus.QUEUED, nxt)
        elif decision == ApprovalStatus.REJECTED:
            self._artifacts.update_status(artifact.id, ArtifactStatus.REJECTED)
            self._runs.update_state(
                run.id,
                RunStatus.FAILED,
                execution.stage,
                error_message=reviewer_notes or "Artifact rejected by reviewer",
            )
        else:
            # REVISION_REQUESTED -> re-queue current stage so worker regenerates with feedback
            self._artifacts.update_status(artifact.id, ArtifactStatus.REJECTED)
            self._runs.update_state(run.id, RunStatus.QUEUED, execution.stage)

        return updated

    def rollback_to_stage(self, run_id: str, target_stage: AnalysisStage) -> AnalysisRun:
        run = self.get_run(run_id)
        if not is_valid_rollback(run.current_stage, target_stage):
            raise ValidationError(
                f"Cannot roll back from '{run.current_stage.value}' to '{target_stage.value}'"
            )
        ts = utc_now_iso()
        for app in self._approvals.list_by_run(run.id):
            if app.status == ApprovalStatus.PENDING:
                self._approvals.update_decision(
                    app.id,
                    ApprovalStatus.SUPERSEDED,
                    reviewer_notes=f"Superseded by rollback to {target_stage.value}",
                    clarification_answers=app.clarification_answers,
                    decided_at=ts,
                )
        return self._runs.update_state(run.id, RunStatus.QUEUED, target_stage)

    def retry_run(self, run_id: str) -> AnalysisRun:
        """Re-queue a failed or cancelled run at its current stage, preserving prior artifacts."""
        run = self.get_run(run_id)
        if run.status not in {RunStatus.FAILED, RunStatus.CANCELLED}:
            raise ValidationError(
                "Only failed or cancelled runs can be retried "
                f"(current status: '{run.status.value}')"
            )
        if run.current_stage == AnalysisStage.FINAL_REVIEW:
            raise ValidationError("Cannot retry a run at final review")
        return self._runs.update_state(
            run.id,
            RunStatus.QUEUED,
            run.current_stage,
            error_message=None,
        )
