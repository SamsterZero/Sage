"""Default agent registry for SAGE stages."""

from __future__ import annotations

from sage.agents.base import BaseAgent
from sage.agents.implementation_planner import ImplementationPlannerAgent
from sage.agents.problem_analyst import ProblemAnalystAgent
from sage.agents.solution_architect import SolutionArchitectAgent
from sage.domain.enums import AnalysisStage


def default_agents() -> dict[AnalysisStage, BaseAgent]:
    """Instantiate the three configurable SAGE agents mapped by stage."""
    return {
        AnalysisStage.PROBLEM_ANALYSIS: ProblemAnalystAgent(),
        AnalysisStage.SOLUTION_DESIGN: SolutionArchitectAgent(),
        AnalysisStage.IMPLEMENTATION_PLAN: ImplementationPlannerAgent(),
    }
