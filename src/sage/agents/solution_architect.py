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
    "Consume the approved ProblemBrief and source context to produce a structured SolutionDesign.\n"
    "Core SAGE Philosophy:\n"
    "- Identify the best solution to the problem; do NOT automatically assume custom software "
    "development is necessary.\n"
    "- Evaluate multiple viable categories: existing SaaS/products (saas_product), "
    "business process changes (process_change), workflow automation (automation), "
    "custom software (custom_software), infrastructure changes (infrastructure), "
    "and hybrids (hybrid).\n"
    "- Compare alternatives across cost, complexity, maintainability, risks, and trade-offs.\n"
    "- Recommend one approach with clear justification and source references.\n\n"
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
