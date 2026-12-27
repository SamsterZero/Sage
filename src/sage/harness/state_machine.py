"""Deterministic stage state machine for the SAGE agent harness."""

from __future__ import annotations

from sage.core.exceptions import ValidationError
from sage.domain.enums import AgentName, AnalysisStage, ArtifactType

_STAGE_SEQUENCE: tuple[AnalysisStage, ...] = (
    AnalysisStage.PROBLEM_ANALYSIS,
    AnalysisStage.SOLUTION_DESIGN,
    AnalysisStage.IMPLEMENTATION_PLAN,
    AnalysisStage.FINAL_REVIEW,
)

_STAGE_TO_AGENT: dict[AnalysisStage, AgentName] = {
    AnalysisStage.PROBLEM_ANALYSIS: AgentName.PROBLEM_ANALYST,
    AnalysisStage.SOLUTION_DESIGN: AgentName.SOLUTION_ARCHITECT,
    AnalysisStage.IMPLEMENTATION_PLAN: AgentName.IMPLEMENTATION_PLANNER,
}

_STAGE_TO_ARTIFACT: dict[AnalysisStage, ArtifactType] = {
    AnalysisStage.PROBLEM_ANALYSIS: ArtifactType.PROBLEM_BRIEF,
    AnalysisStage.SOLUTION_DESIGN: ArtifactType.SOLUTION_DESIGN,
    AnalysisStage.IMPLEMENTATION_PLAN: ArtifactType.IMPLEMENTATION_PLAN,
}


def next_stage(stage: AnalysisStage) -> AnalysisStage | None:
    """Return the next stage in the workflow, or None if at FINAL_REVIEW."""
    idx = _STAGE_SEQUENCE.index(stage)
    if idx + 1 >= len(_STAGE_SEQUENCE):
        return None
    return _STAGE_SEQUENCE[idx + 1]


def stage_to_agent_name(stage: AnalysisStage) -> AgentName:
    if stage not in _STAGE_TO_AGENT:
        raise ValidationError(f"No agent mapped for stage: {stage.value}")
    return _STAGE_TO_AGENT[stage]


def stage_to_artifact_type(stage: AnalysisStage) -> ArtifactType:
    if stage not in _STAGE_TO_ARTIFACT:
        raise ValidationError(f"No artifact type mapped for stage: {stage.value}")
    return _STAGE_TO_ARTIFACT[stage]


def is_valid_rollback(current: AnalysisStage, target: AnalysisStage) -> bool:
    return _STAGE_SEQUENCE.index(target) <= _STAGE_SEQUENCE.index(current)
