"""Domain enumerations aligned with PostgreSQL enum types."""

from __future__ import annotations

from enum import StrEnum


class ProjectStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    COMPLETED = "completed"


class SourceType(StrEnum):
    MANUAL = "manual"
    MOM_JSON = "mom_json"
    MOM_MARKDOWN = "mom_markdown"
    MARKDOWN = "markdown"
    PDF = "pdf"
    DOCX = "docx"


class ProcessingStatus(StrEnum):
    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


class ProviderType(StrEnum):
    OLLAMA = "ollama"
    LLAMACPP = "llamacpp"
    LMSTUDIO = "lmstudio"
    VLLM = "vllm"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    OPENAI_COMPATIBLE = "openai_compatible"


class ProviderErrorKind(StrEnum):
    CONNECTION = "connection"
    TIMEOUT = "timeout"
    AUTHENTICATION = "authentication"
    MODEL_NOT_FOUND = "model_not_found"
    UNSUPPORTED_CAPABILITY = "unsupported_capability"
    RATE_LIMIT = "rate_limit"
    RESPONSE_ERROR = "response_error"


class RuntimeMode(StrEnum):
    EXTERNAL = "external"
    MANAGED = "managed"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AnalysisStage(StrEnum):
    PROBLEM_ANALYSIS = "problem_analysis"
    SOLUTION_DESIGN = "solution_design"
    IMPLEMENTATION_PLAN = "implementation_plan"
    FINAL_REVIEW = "final_review"


class AgentName(StrEnum):
    PROBLEM_ANALYST = "problem_analyst"
    SOLUTION_ARCHITECT = "solution_architect"
    IMPLEMENTATION_PLANNER = "implementation_planner"


class ExecutionStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


class ArtifactType(StrEnum):
    PROBLEM_BRIEF = "problem_brief"
    SOLUTION_DESIGN = "solution_design"
    IMPLEMENTATION_PLAN = "implementation_plan"


class ArtifactCreator(StrEnum):
    AGENT = "agent"
    USER = "user"


class ArtifactStatus(StrEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVISION_REQUESTED = "revision_requested"
    SUPERSEDED = "superseded"


class DecisionType(StrEnum):
    PROBLEM_BRIEF_APPROVAL = "problem_brief_approval"
    SOLUTION_SELECTION = "solution_selection"
    IMPLEMENTATION_PLAN_APPROVAL = "implementation_plan_approval"
    STAGE_ROLLBACK = "stage_rollback"


class IntegrationType(StrEnum):
    MOM_IMPORT = "mom_import"
    WEBHOOK = "webhook"
    EXPORT = "export"
