"""Sequential background worker for executing queued SAGE analysis runs."""

from __future__ import annotations

import threading
from collections.abc import Callable

from sage.agents.base import BaseAgent
from sage.agents.registry import default_agents
from sage.core.config import Settings
from sage.core.exceptions import SageError
from sage.core.logging import configure_logging, get_logger
from sage.domain.entities import ModelConfiguration
from sage.domain.enums import AnalysisStage, RunStatus
from sage.harness.context import ContextBuilder
from sage.harness.runner import HarnessRunner
from sage.providers.base import ModelProvider
from sage.providers.registry import create_provider
from sage.storage.sqlite.connection import DatabaseManager
from sage.storage.sqlite.repos import (
    SQLiteAgentModelAssignmentRepository,
    SQLiteModelConfigRepository,
    SQLiteProjectRepository,
    SQLiteSourceRepository,
)
from sage.storage.sqlite.workflow_repos import (
    SQLiteAgentArtifactRepository,
    SQLiteAgentExecutionRepository,
    SQLiteAnalysisRunRepository,
    SQLiteApprovalRepository,
)

_logger = get_logger("worker")

ProviderFactory = Callable[[ModelConfiguration], ModelProvider]


class SageWorker:
    """Polls SQLite for queued runs and executes one stage at a time sequentially."""

    def __init__(
        self,
        db: DatabaseManager,
        agents: dict[AnalysisStage, BaseAgent],
        provider_factory: ProviderFactory | None = None,
        max_attempts: int = 3,
    ) -> None:
        self._db = db
        self._agents = agents
        self._provider_factory = provider_factory or create_provider

        self._runs = SQLiteAnalysisRunRepository(db)
        self._executions = SQLiteAgentExecutionRepository(db)
        self._artifacts = SQLiteAgentArtifactRepository(db)
        self._approvals = SQLiteApprovalRepository(db)
        self._models = SQLiteModelConfigRepository(db)
        self._assignments = SQLiteAgentModelAssignmentRepository(db)
        self._projects = SQLiteProjectRepository(db)
        self._sources = SQLiteSourceRepository(db)

        self._context_builder = ContextBuilder(
            self._projects, self._sources, self._artifacts, self._approvals
        )
        self._runner = HarnessRunner(
            self._runs,
            self._executions,
            self._artifacts,
            self._approvals,
            max_attempts=max_attempts,
        )

    def run_once(self) -> bool:
        """Claim and execute at most one queued run stage. Returns True if work was found."""
        run = self._runs.claim_next_queued()
        if run is None:
            return False

        if run.current_stage == AnalysisStage.FINAL_REVIEW:
            self._runs.update_state(run.id, RunStatus.COMPLETED, AnalysisStage.FINAL_REVIEW)
            return True

        agent = self._agents.get(run.current_stage)
        if agent is None:
            self._runs.update_state(
                run.id,
                RunStatus.FAILED,
                run.current_stage,
                error_message=f"No agent registered for stage: {run.current_stage.value}",
            )
            return True

        model_config: ModelConfiguration | None = None
        if run.model_config_id:
            model_config = self._models.get(run.model_config_id)
        else:
            assignment = self._assignments.get(agent.agent_name)
            if assignment is not None:
                model_config = self._models.get(assignment.model_config_id)
            if model_config is None:
                model_config = self._models.get_default()
        if model_config is None:
            self._runs.update_state(
                run.id,
                RunStatus.FAILED,
                run.current_stage,
                error_message="No model configuration available for execution",
            )
            return True

        try:
            context = self._context_builder.build(run, model_config.context_window)
            provider = self._provider_factory(model_config)
            self._runner.execute_stage(run, agent, context, provider, model_config)
        except SageError as exc:
            _logger.error(
                "Run stage failed",
                extra={"extra_data": {"run_id": run.id, "error": str(exc)}},
            )
        except Exception as exc:
            _logger.exception(
                "Unexpected worker error",
                extra={"extra_data": {"run_id": run.id, "error": str(exc)}},
            )
            self._runs.update_state(
                run.id,
                RunStatus.FAILED,
                run.current_stage,
                error_message=f"Unexpected worker error: {exc}",
            )
        return True

    def run_forever(
        self,
        poll_interval: float = 2.0,
        stop_event: threading.Event | None = None,
    ) -> None:
        """Continuously poll for queued runs until stop_event is set."""
        stopper = stop_event or threading.Event()
        _logger.info("SAGE worker started", extra={"extra_data": {"poll_interval": poll_interval}})
        while not stopper.is_set():
            did_work = self.run_once()
            if not did_work:
                stopper.wait(poll_interval)
        _logger.info("SAGE worker stopped")


def main() -> None:
    """CLI entrypoint for running sage-worker."""
    cfg = Settings()
    cfg.ensure_directories()
    configure_logging(cfg.resolved_log_level(), env=cfg.env)
    db = DatabaseManager(cfg.resolved_db_path)
    db.migrate()
    db.seed_defaults(cfg)

    worker = SageWorker(db, agents=default_agents())
    worker.run_forever()


if __name__ == "__main__":
    main()
