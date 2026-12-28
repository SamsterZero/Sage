"""Solution Architect agent implementation."""

from __future__ import annotations

from pydantic import BaseModel

from sage.agents.base import AgentContext
from sage.agents.prompts import ANTI_HALLUCINATION_RULES, format_context_prompt
from sage.domain.contracts import SolutionDesign
from sage.domain.enums import AgentName, AnalysisStage, ArtifactType
from sage.providers.base import LLMMessage, LLMRequest

_SYSTEM_PROMPT = (
    "You are the SAGE Solution Architect.\n"
    "Consume the approved ProblemBrief and source context to produce a rigorous, "
    "well-reasoned SolutionDesign.\n"
    "Core SAGE Philosophy:\n"
    "- Identify the best solution to the problem; do NOT automatically assume custom software "
    "development is necessary.\n"
    "- Compare at least 2 distinct alternative_approaches across viable categories "
    "(saas_product, process_change, automation, custom_software, infrastructure, hybrid) "
    "with concrete pros, cons, estimated_cost_tier, complexity, and maintainability.\n"
    "- Select recommended_approach with clear justification, explicit trade_offs, "
    "comparison_criteria, technology_recommendations, and a concrete architecture overview "
    "(components, boundaries, data flow).\n"
    "- Identify specific risks with likelihood, impact, and actionable mitigations.\n\n"
    + ANTI_HALLUCINATION_RULES
)


class SolutionArchitectAgent:
    agent_name: AgentName = AgentName.SOLUTION_ARCHITECT
    stage: AnalysisStage = AnalysisStage.SOLUTION_DESIGN
    artifact_type: ArtifactType = ArtifactType.SOLUTION_DESIGN
    output_model: type[BaseModel] = SolutionDesign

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
