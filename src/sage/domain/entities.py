"""Normalized domain entity models matching the PostgreSQL schema."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from sage.domain.enums import (
    AgentName,
    AnalysisStage,
    ApprovalStatus,
    ArtifactCreator,
    ArtifactStatus,
    ArtifactType,
    DecisionType,
    ExecutionStatus,
    IntegrationType,
    ProcessingStatus,
    ProjectStatus,
    ProviderType,
    RunStatus,
    RuntimeMode,
    SourceType,
)


class Workspace(BaseModel):
    id: str
    name: str
    slug: str
    is_personal: bool = False
    created_at: str
    updated_at: str


class Client(BaseModel):
    id: str
    workspace_id: str | None = None
    name: str
    notes: str | None = None
    created_at: str
    updated_at: str


class Project(BaseModel):
    id: str
    workspace_id: str | None = None
    client_id: str | None = None
    name: str
    description: str | None = None
    status: ProjectStatus = ProjectStatus.ACTIVE
    created_at: str
    updated_at: str


class Source(BaseModel):
    id: str
    project_id: str
    name: str
    source_type: SourceType
    file_path: str | None = None
    content_hash: str
    processing_status: ProcessingStatus = ProcessingStatus.PENDING
    metadata: dict[str, Any] = Field(default_factory=dict)
    imported_at: str


class SourceChunk(BaseModel):
    id: int | None = None
    source_id: str
    chunk_index: int = Field(ge=0)
    content: str
    location: dict[str, Any] = Field(default_factory=dict)
    token_estimate: int = Field(default=0, ge=0)


class SourceSearchHit(BaseModel):
    chunk: SourceChunk
    source_name: str
    source_type: SourceType
    rank: float


class ProviderCapabilities(BaseModel):
    text_generation: bool = True
    structured_json: bool = False
    tool_calling: bool = False
    streaming: bool = False
    embeddings: bool = False
    vision: bool = False
    model_discovery: bool = True


class ModelConfiguration(BaseModel):
    id: str
    name: str
    provider_type: ProviderType
    runtime_mode: RuntimeMode
    endpoint: str
    model_identifier: str
    context_window: int = Field(gt=0)
    generation_params: dict[str, Any] = Field(default_factory=dict)
    secret_ref: str | None = None
    has_api_key: bool = False
    capabilities: ProviderCapabilities = Field(default_factory=ProviderCapabilities)
    provider_config: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False
    created_at: str
    updated_at: str


class AgentModelAssignment(BaseModel):
    agent_name: AgentName
    model_config_id: str
    updated_at: str


class AnalysisRun(BaseModel):
    id: str
    project_id: str
    status: RunStatus = RunStatus.QUEUED
    current_stage: AnalysisStage = AnalysisStage.PROBLEM_ANALYSIS
    auto_advance: bool = False
    model_config_id: str | None = None
    error_message: str | None = None
    created_at: str
    updated_at: str


class AgentExecution(BaseModel):
    id: str
    run_id: str
    agent_name: AgentName
    stage: AnalysisStage
    attempt: int = Field(default=1, ge=1)
    status: ExecutionStatus = ExecutionStatus.RUNNING
    model_snapshot: dict[str, Any] = Field(default_factory=dict)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    duration_ms: int | None = Field(default=None, ge=0)
    error_message: str | None = None
    started_at: str
    finished_at: str | None = None


class AgentArtifact(BaseModel):
    id: str
    execution_id: str
    artifact_type: ArtifactType
    version: int = Field(ge=1)
    parent_artifact_id: str | None = None
    created_by: ArtifactCreator
    schema_version: str = "1.0"
    content: dict[str, Any] = Field(default_factory=dict)
    status: ArtifactStatus = ArtifactStatus.DRAFT
    created_at: str


class Approval(BaseModel):
    id: str
    artifact_id: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    reviewer_notes: str | None = None
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    decided_at: str | None = None
    created_at: str


class Decision(BaseModel):
    id: str
    artifact_id: str
    title: str
    decision_type: DecisionType
    selected_option: str
    alternatives_considered: list[str] = Field(default_factory=list)
    rationale: str
    created_at: str


class IntegrationConfiguration(BaseModel):
    id: str
    workspace_id: str
    name: str
    integration_type: IntegrationType
    config: dict[str, Any] = Field(default_factory=dict)
    secret_ref: str | None = None
    is_enabled: bool = True
    created_at: str
    updated_at: str
