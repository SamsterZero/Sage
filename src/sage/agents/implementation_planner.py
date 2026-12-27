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
    "Consume the approved ProblemBrief and SolutionDesign to produce an actionable "
    "ImplementationPlan.\n"
    "Responsibilities:\n"
    "- Break implementation into clear phases and tasks with dependencies.\n"
    "- Define concrete deliverables, acceptance criteria, prerequisites, and risks.\n"
    "- Provide estimates ONLY when sufficient information exists; otherwise mark "
    "estimate_confidence as 'insufficient_info' or 'low' and explain why.\n\n"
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
