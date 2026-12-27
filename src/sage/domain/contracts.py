"""Versioned Pydantic contracts for structured agent outputs."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    """Links an extracted claim or recommendation back to an ingested chunk."""

    source_id: str
    chunk_id: int
    source_name: str
    location: str | None = None
    excerpt: str | None = None


class Stakeholder(BaseModel):
    name_or_role: str
    interests: list[str] = Field(default_factory=list)
    influence: str = "medium"
    source_references: list[SourceReference] = Field(default_factory=list[SourceReference])


class RequirementItem(BaseModel):
    id: str
    description: str
    priority: str = "should"
    source_references: list[SourceReference] = Field(default_factory=list[SourceReference])


class RiskItem(BaseModel):
    description: str
    likelihood: str = "medium"
    impact: str = "medium"
    mitigation: str = ""


class SolutionCategory(StrEnum):
    SAAS_PRODUCT = "saas_product"
    PROCESS_CHANGE = "process_change"
    AUTOMATION = "automation"
    CUSTOM_SOFTWARE = "custom_software"
    INFRASTRUCTURE = "infrastructure"
    HYBRID = "hybrid"


class SolutionOption(BaseModel):
    id: str
    name: str
    category: SolutionCategory
    summary: str
    pros: list[str] = Field(default_factory=list)
    cons: list[str] = Field(default_factory=list)
    estimated_cost_tier: str = "unknown"
    complexity: str = "medium"
    maintainability: str = "medium"


class EstimateConfidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT_INFO = "insufficient_info"


class ImplementationPhase(BaseModel):
    id: str
    name: str
    objective: str
    deliverables: list[str] = Field(default_factory=list)


class ImplementationTask(BaseModel):
    id: str
    phase_id: str
    title: str
    description: str
    dependencies: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    estimate: str | None = None
    estimate_confidence: EstimateConfidence = EstimateConfidence.INSUFFICIENT_INFO


class ProblemBrief(BaseModel):
    """Structured output contract for the Problem Analyst agent."""

    schema_version: str = "1.0"
    executive_summary: str
    business_objectives: list[str] = Field(default_factory=list)
    stakeholders: list[Stakeholder] = Field(default_factory=list[Stakeholder])
    current_situation: str
    identified_problems: list[str] = Field(default_factory=list)
    functional_requirements: list[RequirementItem] = Field(default_factory=list[RequirementItem])
    non_functional_requirements: list[RequirementItem] = Field(
        default_factory=list[RequirementItem]
    )
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    contradictions_or_gaps: list[str] = Field(default_factory=list)
    source_references: list[SourceReference] = Field(default_factory=list[SourceReference])


class SolutionDesign(BaseModel):
    """Structured output contract for the Solution Architect agent."""

    schema_version: str = "1.0"
    recommended_approach: SolutionOption
    alternative_approaches: list[SolutionOption] = Field(default_factory=list[SolutionOption])
    comparison_criteria: list[str] = Field(default_factory=list)
    trade_offs: list[str] = Field(default_factory=list)
    architecture: str | None = None
    technology_recommendations: list[str] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list[RiskItem])
    estimated_complexity: str = "medium"
    justification: str
    source_references: list[SourceReference] = Field(default_factory=list[SourceReference])


class ImplementationPlan(BaseModel):
    """Structured output contract for the Implementation Planner agent."""

    schema_version: str = "1.0"
    objectives: list[str] = Field(default_factory=list)
    phases: list[ImplementationPhase] = Field(default_factory=list[ImplementationPhase])
    tasks: list[ImplementationTask] = Field(default_factory=list[ImplementationTask])
    dependencies: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    risks: list[RiskItem] = Field(default_factory=list[RiskItem])
    estimates_and_confidence: str
    prerequisites: list[str] = Field(default_factory=list)
    source_references: list[SourceReference] = Field(default_factory=list[SourceReference])
