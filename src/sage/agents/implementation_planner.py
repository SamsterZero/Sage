"""Implementation Planner agent implementation."""

from __future__ import annotations

from pydantic import BaseModel

from sage.agents.base import AgentContext
from sage.agents.prompts import ANTI_HALLUCINATION_RULES, format_context_prompt
from sage.domain.contracts import ImplementationPlan
from sage.domain.enums import AgentName, AnalysisStage, ArtifactType
from sage.providers.base import LLMMessage, LLMRequest

_SYSTEM_PROMPT = (
    "You are the SAGE Implementation Planner.\n"
    "Consume the approved ProblemBrief and SolutionDesign to produce an execution-ready "
    "ImplementationPlan.\n"
    "Responsibilities:\n"
    "- Define clear objectives, prerequisites, and sequential phases (P1, P2, ...) with "
    "concrete deliverables.\n"
    "- Break each phase into actionable tasks (T-1, T-2, ...) linked by phase_id, explicit "
    "dependencies, deliverables, and testable acceptance_criteria.\n"
    "- Provide realistic estimates ONLY when sufficient information exists; otherwise set "
    "estimate_confidence to 'insufficient_info' or 'low' and explain why in "
    "estimates_and_confidence.\n"
    "- Document key implementation risks with likelihood, impact, and mitigations.\n\n"
    + ANTI_HALLUCINATION_RULES
)


class ImplementationPlannerAgent:
    agent_name: AgentName = AgentName.IMPLEMENTATION_PLANNER
    stage: AnalysisStage = AnalysisStage.IMPLEMENTATION_PLAN
    artifact_type: ArtifactType = ArtifactType.IMPLEMENTATION_PLAN
    output_model: type[BaseModel] = ImplementationPlan

    def __init__(self, temperature: float = 0.2) -> None:
        self._temperature = temperature

    def build_request(self, context: AgentContext) -> LLMRequest:
        return LLMRequest(
            system_prompt=_SYSTEM_PROMPT,
            messages=[
                LLMMessage(
                    role="user",
                    content=format_context_prompt(context, self.output_model),
                )
            ],
            json_schema=self.output_model.model_json_schema(),
            temperature=self._temperature,
        )
