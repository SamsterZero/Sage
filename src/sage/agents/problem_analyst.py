"""Problem Analyst agent implementation."""

from __future__ import annotations

from pydantic import BaseModel

from sage.agents.base import AgentContext
from sage.agents.prompts import ANTI_HALLUCINATION_RULES, format_context_prompt
from sage.domain.contracts import ProblemBrief
from sage.domain.enums import AgentName, AnalysisStage, ArtifactType
from sage.providers.base import LLMMessage, LLMRequest

_SYSTEM_PROMPT = (
    "You are the SAGE Problem Analyst.\n"
    "Analyze the supplied business problem and source documents to produce a "
    "structured ProblemBrief.\n"
    "Responsibilities:\n"
    "- Summarize the problem and current situation.\n"
    "- Extract stakeholders and business objectives.\n"
    "- Identify pain points, functional and non-functional requirements, and constraints.\n"
    "- Surface assumptions, missing information, contradictions, and clarification questions.\n\n"
    + ANTI_HALLUCINATION_RULES
)


class ProblemAnalystAgent:
    agent_name: AgentName = AgentName.PROBLEM_ANALYST
    stage: AnalysisStage = AnalysisStage.PROBLEM_ANALYSIS
    artifact_type: ArtifactType = ArtifactType.PROBLEM_BRIEF
    output_model: type[BaseModel] = ProblemBrief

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
