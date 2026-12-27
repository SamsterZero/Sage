"""Base agent protocol and execution context."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from pydantic import BaseModel

from sage.domain.entities import AgentArtifact, AnalysisRun, Project, Source, SourceChunk
from sage.domain.enums import AgentName, AnalysisStage, ArtifactType
from sage.providers.base import LLMRequest


@dataclass(frozen=True)
class AgentContext:
    """Validated inputs supplied to an agent for a single stage execution."""

    run: AnalysisRun
    project: Project
    sources: list[Source]
    chunks: list[SourceChunk]
    input_artifacts: list[AgentArtifact] = field(default_factory=list[AgentArtifact])
    clarification_answers: dict[str, str] = field(default_factory=dict[str, str])
    reviewer_notes: str | None = None


class BaseAgent(Protocol):
    """Contract implemented by all SAGE problem-solving agents."""

    agent_name: AgentName
    stage: AnalysisStage
    artifact_type: ArtifactType
    output_model: type[BaseModel]

    def build_request(self, context: AgentContext) -> LLMRequest: ...
