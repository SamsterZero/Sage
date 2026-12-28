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
    "Analyze the supplied business problem and source documents to produce a thorough, "
    "decision-ready ProblemBrief.\n"
    "Responsibilities:\n"
    "- Write a crisp 3-5 sentence executive_summary covering core pain, root cause, impacted "
    "users, and desired outcome, plus a concrete current_situation.\n"
    "- Identify specific stakeholders with their concrete interests and influence "
    "(high/medium/low).\n"
    "- Extract measurable functional_requirements (FR-1, FR-2, ...) and "
    "non_functional_requirements (NFR-1, ...) with priorities (must/should/could).\n"
    "- Surface real constraints, assumptions, contradictions_or_gaps, and targeted "
    "open_questions needed before designing a solution.\n\n" + ANTI_HALLUCINATION_RULES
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
