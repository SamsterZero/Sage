"""PostgreSQL storage backend factory."""

from __future__ import annotations

from dataclasses import dataclass

from sage.core.config import Settings
from sage.storage.postgres.connection import PostgresDatabaseManager
from sage.storage.postgres.repos import (
    PostgresAgentModelAssignmentRepository,
    PostgresClientRepository,
    PostgresIntegrationConfigRepository,
    PostgresModelConfigRepository,
    PostgresProjectRepository,
    PostgresSourceRepository,
    PostgresWorkspaceRepository,
)
from sage.storage.postgres.workflow_repos import (
    PostgresAgentArtifactRepository,
    PostgresAgentExecutionRepository,
    PostgresAnalysisRunRepository,
    PostgresApprovalRepository,
    PostgresDecisionRepository,
)
from sage.storage.repositories import (
    AgentArtifactRepository,
    AgentExecutionRepository,
    AgentModelAssignmentRepository,
    AnalysisRunRepository,
    ApprovalRepository,
    ClientRepository,
    DecisionRepository,
    IntegrationConfigRepository,
    ModelConfigRepository,
    ProjectRepository,
    SourceRepository,
    WorkspaceRepository,
)

DatabaseBackend = PostgresDatabaseManager


@dataclass(frozen=True)
class RepositoryBundle:
    workspaces: WorkspaceRepository
    clients: ClientRepository
    projects: ProjectRepository
    models: ModelConfigRepository
    assignments: AgentModelAssignmentRepository
    integrations: IntegrationConfigRepository
    sources: SourceRepository
    runs: AnalysisRunRepository
    executions: AgentExecutionRepository
    artifacts: AgentArtifactRepository
    approvals: ApprovalRepository
    decisions: DecisionRepository


def create_database_manager(cfg: Settings) -> PostgresDatabaseManager:
    """Create the PostgreSQL database manager from SAGE_DATABASE_URL."""
    return PostgresDatabaseManager(cfg.database_url)


def create_repositories(db: PostgresDatabaseManager) -> RepositoryBundle:
    """Construct PostgreSQL repository implementations."""
    return RepositoryBundle(
        workspaces=PostgresWorkspaceRepository(db),
        clients=PostgresClientRepository(db),
        projects=PostgresProjectRepository(db),
        models=PostgresModelConfigRepository(db),
        assignments=PostgresAgentModelAssignmentRepository(db),
        integrations=PostgresIntegrationConfigRepository(db),
        sources=PostgresSourceRepository(db),
        runs=PostgresAnalysisRunRepository(db),
        executions=PostgresAgentExecutionRepository(db),
        artifacts=PostgresAgentArtifactRepository(db),
        approvals=PostgresApprovalRepository(db),
        decisions=PostgresDecisionRepository(db),
    )
