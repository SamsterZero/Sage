"""PostgreSQL repositories for analysis runs, executions, artifacts, approvals, and decisions."""

from __future__ import annotations

from typing import Any, cast

import psycopg
from psycopg.types.json import Jsonb

from sage.core.exceptions import ConflictError, NotFoundError
from sage.core.security import utc_now_iso
from sage.domain.entities import (
    AgentArtifact,
    AgentExecution,
    AnalysisRun,
    Approval,
    Decision,
)
from sage.domain.enums import (
    AgentName,
    AnalysisStage,
    ApprovalStatus,
    ArtifactCreator,
    ArtifactStatus,
    ArtifactType,
    DecisionType,
    ExecutionStatus,
    RunStatus,
)
from sage.storage.postgres.connection import PostgresDatabaseManager
from sage.storage.postgres.repos import as_dict, opt_ts_iso, opt_uuid_str, ts_iso


def _as_list(value: Any) -> list[object]:
    if isinstance(value, list):
        return cast(list[object], value)
    return []


class PostgresAnalysisRunRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> AnalysisRun:
        return AnalysisRun(
            id=str(row["id"]),
            project_id=str(row["project_id"]),
            status=RunStatus(str(row["status"])),
            current_stage=AnalysisStage(str(row["current_stage"])),
            auto_advance=bool(row["auto_advance"]),
            model_config_id=opt_uuid_str(row["model_config_id"]),
            error_message=cast(str | None, row["error_message"]),
            created_at=ts_iso(row["created_at"]),
            updated_at=ts_iso(row["updated_at"]),
        )

    def create(self, run: AnalysisRun) -> AnalysisRun:
        with self._db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO analysis_runs (
                    id, project_id, status, current_stage, auto_advance,
                    model_config_id, error_message, created_at, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    run.id,
                    run.project_id,
                    run.status.value,
                    run.current_stage.value,
                    run.auto_advance,
                    run.model_config_id,
                    run.error_message,
                    run.created_at,
                    run.updated_at,
                ),
            )
        return run

    def get(self, run_id: str) -> AnalysisRun | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM analysis_runs WHERE id = %s",
                (run_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def list_by_project(self, project_id: str) -> list[AnalysisRun]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM analysis_runs WHERE project_id = %s ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def claim_next_queued(self) -> AnalysisRun | None:
        now = utc_now_iso()
        with self._db.transaction() as conn:
            row = conn.execute(
                """
                SELECT id FROM analysis_runs
                WHERE status = 'queued'
                ORDER BY created_at ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
                """
            ).fetchone()
            if row is None:
                return None
            updated = conn.execute(
                """
                UPDATE analysis_runs
                SET status = 'running', updated_at = %s
                WHERE id = %s
                RETURNING *
                """,
                (now, str(row["id"])),
            ).fetchone()
        return self._row_to_entity(updated) if updated else None

    def update_state(
        self,
        run_id: str,
        status: RunStatus,
        current_stage: AnalysisStage,
        error_message: str | None = None,
    ) -> AnalysisRun:
        now = utc_now_iso()
        with self._db.transaction() as conn:
            row = conn.execute(
                """
                UPDATE analysis_runs
                SET status = %s, current_stage = %s, error_message = %s, updated_at = %s
                WHERE id = %s
                RETURNING *
                """,
                (status.value, current_stage.value, error_message, now, run_id),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"AnalysisRun not found: {run_id}")
        return self._row_to_entity(row)


class PostgresAgentExecutionRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> AgentExecution:
        return AgentExecution(
            id=str(row["id"]),
            run_id=str(row["run_id"]),
            agent_name=AgentName(str(row["agent_name"])),
            stage=AnalysisStage(str(row["stage"])),
            attempt=int(row["attempt"]),
            status=ExecutionStatus(str(row["status"])),
            model_snapshot=as_dict(row["model_snapshot_json"]),
            prompt_tokens=cast(int | None, row["prompt_tokens"]),
            completion_tokens=cast(int | None, row["completion_tokens"]),
            duration_ms=cast(int | None, row["duration_ms"]),
            error_message=cast(str | None, row["error_message"]),
            started_at=ts_iso(row["started_at"]),
            finished_at=opt_ts_iso(row["finished_at"]),
        )

    def create(self, execution: AgentExecution, input_artifact_ids: list[str]) -> AgentExecution:
        with self._db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO agent_executions (
                    id, run_id, agent_name, stage, attempt, status, model_snapshot_json,
                    prompt_tokens, completion_tokens, duration_ms, error_message,
                    started_at, finished_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    execution.id,
                    execution.run_id,
                    execution.agent_name.value,
                    execution.stage.value,
                    execution.attempt,
                    execution.status.value,
                    Jsonb(execution.model_snapshot),
                    execution.prompt_tokens,
                    execution.completion_tokens,
                    execution.duration_ms,
                    execution.error_message,
                    execution.started_at,
                    execution.finished_at,
                ),
            )
            if input_artifact_ids:
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO agent_execution_inputs (execution_id, artifact_id)
                        VALUES (%s, %s)
                        """,
                        [(execution.id, art_id) for art_id in input_artifact_ids],
                    )
        return execution

    def get(self, execution_id: str) -> AgentExecution | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM agent_executions WHERE id = %s",
                (execution_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def list_by_run(self, run_id: str) -> list[AgentExecution]:
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM agent_executions
                WHERE run_id = %s
                ORDER BY started_at ASC, attempt ASC
                """,
                (run_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def list_input_artifact_ids(self, execution_id: str) -> list[str]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT artifact_id FROM agent_execution_inputs WHERE execution_id = %s",
                (execution_id,),
            ).fetchall()
        return [str(r["artifact_id"]) for r in rows]

    def update(self, execution: AgentExecution) -> AgentExecution:
        with self._db.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE agent_executions
                SET status = %s, prompt_tokens = %s, completion_tokens = %s,
                    duration_ms = %s, error_message = %s, finished_at = %s
                WHERE id = %s
                """,
                (
                    execution.status.value,
                    execution.prompt_tokens,
                    execution.completion_tokens,
                    execution.duration_ms,
                    execution.error_message,
                    execution.finished_at,
                    execution.id,
                ),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"AgentExecution not found: {execution.id}")
        return execution


class PostgresAgentArtifactRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> AgentArtifact:
        return AgentArtifact(
            id=str(row["id"]),
            execution_id=str(row["execution_id"]),
            artifact_type=ArtifactType(str(row["artifact_type"])),
            version=int(row["version"]),
            parent_artifact_id=opt_uuid_str(row["parent_artifact_id"]),
            created_by=ArtifactCreator(str(row["created_by"])),
            schema_version=str(row["schema_version"]),
            content=as_dict(row["content_json"]),
            status=ArtifactStatus(str(row["status"])),
            created_at=ts_iso(row["created_at"]),
        )

    def create(self, artifact: AgentArtifact) -> AgentArtifact:
        try:
            with self._db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO agent_artifacts (
                        id, execution_id, artifact_type, version, parent_artifact_id,
                        created_by, schema_version, content_json, status, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        artifact.id,
                        artifact.execution_id,
                        artifact.artifact_type.value,
                        artifact.version,
                        artifact.parent_artifact_id,
                        artifact.created_by.value,
                        artifact.schema_version,
                        Jsonb(artifact.content),
                        artifact.status.value,
                        artifact.created_at,
                    ),
                )
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Artifact constraint violation: {exc}") from exc
        return artifact

    def create_next_version(self, artifact: AgentArtifact) -> AgentArtifact:
        """Atomically allocate the next version for (execution_id, artifact_type) and insert."""
        lock_key = f"artifact:{artifact.execution_id}:{artifact.artifact_type.value}"
        try:
            with self._db.transaction() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (lock_key,))
                row = conn.execute(
                    """
                    SELECT COALESCE(MAX(version), 0) + 1 AS next_v
                    FROM agent_artifacts
                    WHERE execution_id = %s AND artifact_type = %s
                    """,
                    (artifact.execution_id, artifact.artifact_type.value),
                ).fetchone()
                assert row is not None
                next_v = int(row["next_v"])
                conn.execute(
                    """
                    INSERT INTO agent_artifacts (
                        id, execution_id, artifact_type, version, parent_artifact_id,
                        created_by, schema_version, content_json, status, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        artifact.id,
                        artifact.execution_id,
                        artifact.artifact_type.value,
                        next_v,
                        artifact.parent_artifact_id,
                        artifact.created_by.value,
                        artifact.schema_version,
                        Jsonb(artifact.content),
                        artifact.status.value,
                        artifact.created_at,
                    ),
                )
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Artifact constraint violation: {exc}") from exc
        return artifact.model_copy(update={"version": next_v})

    def get(self, artifact_id: str) -> AgentArtifact | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM agent_artifacts WHERE id = %s",
                (artifact_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def list_by_run(self, run_id: str) -> list[AgentArtifact]:
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT aa.* FROM agent_artifacts aa
                JOIN agent_executions ae ON ae.id = aa.execution_id
                WHERE ae.run_id = %s
                ORDER BY aa.created_at ASC, aa.version ASC
                """,
                (run_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def list_by_project(self, project_id: str) -> list[AgentArtifact]:
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT aa.* FROM agent_artifacts aa
                JOIN agent_executions ae ON ae.id = aa.execution_id
                JOIN analysis_runs ar ON ar.id = ae.run_id
                WHERE ar.project_id = %s
                ORDER BY aa.created_at ASC, aa.version ASC
                """,
                (project_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def get_latest_for_run_stage(self, run_id: str, stage: AnalysisStage) -> AgentArtifact | None:
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT aa.* FROM agent_artifacts aa
                JOIN agent_executions ae ON ae.id = aa.execution_id
                WHERE ae.run_id = %s AND ae.stage = %s
                ORDER BY aa.created_at DESC, aa.version DESC
                LIMIT 1
                """,
                (run_id, stage.value),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def next_version(self, execution_id: str, artifact_type: str) -> int:
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(MAX(version), 0) AS max_v
                FROM agent_artifacts
                WHERE execution_id = %s AND artifact_type = %s
                """,
                (execution_id, artifact_type),
            ).fetchone()
        assert row is not None
        return int(row["max_v"]) + 1

    def update_status(self, artifact_id: str, status: ArtifactStatus) -> AgentArtifact:
        with self._db.transaction() as conn:
            row = conn.execute(
                """
                UPDATE agent_artifacts SET status = %s WHERE id = %s RETURNING *
                """,
                (status.value, artifact_id),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"AgentArtifact not found: {artifact_id}")
        return self._row_to_entity(row)


class PostgresApprovalRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> Approval:
        raw_answers = as_dict(row["clarification_answers_json"])
        answers = {str(k): str(v) for k, v in raw_answers.items()}
        return Approval(
            id=str(row["id"]),
            artifact_id=str(row["artifact_id"]),
            status=ApprovalStatus(str(row["status"])),
            reviewer_notes=cast(str | None, row["reviewer_notes"]),
            clarification_answers=answers,
            decided_at=opt_ts_iso(row["decided_at"]),
            created_at=ts_iso(row["created_at"]),
        )

    def create(self, approval: Approval) -> Approval:
        try:
            with self._db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO approvals (
                        id, artifact_id, status, reviewer_notes,
                        clarification_answers_json, decided_at, created_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        approval.id,
                        approval.artifact_id,
                        approval.status.value,
                        approval.reviewer_notes,
                        Jsonb(approval.clarification_answers),
                        approval.decided_at,
                        approval.created_at,
                    ),
                )
        except psycopg.IntegrityError as exc:
            raise ConflictError(f"Approval constraint violation: {exc}") from exc
        return approval

    def get(self, approval_id: str) -> Approval | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM approvals WHERE id = %s",
                (approval_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def get_pending_for_artifact(self, artifact_id: str) -> Approval | None:
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM approvals WHERE artifact_id = %s AND status = 'pending'",
                (artifact_id,),
            ).fetchone()
        return self._row_to_entity(row) if row else None

    def list_by_artifact(self, artifact_id: str) -> list[Approval]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE artifact_id = %s ORDER BY created_at ASC",
                (artifact_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def list_by_run(self, run_id: str) -> list[Approval]:
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT ap.* FROM approvals ap
                JOIN agent_artifacts aa ON aa.id = ap.artifact_id
                JOIN agent_executions ae ON ae.id = aa.execution_id
                WHERE ae.run_id = %s
                ORDER BY ap.created_at ASC
                """,
                (run_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def update_decision(
        self,
        approval_id: str,
        status: ApprovalStatus,
        reviewer_notes: str | None,
        clarification_answers: dict[str, str],
        decided_at: str,
    ) -> Approval:
        with self._db.transaction() as conn:
            row = conn.execute(
                """
                UPDATE approvals
                SET status = %s, reviewer_notes = %s,
                    clarification_answers_json = %s, decided_at = %s
                WHERE id = %s
                RETURNING *
                """,
                (
                    status.value,
                    reviewer_notes,
                    Jsonb(clarification_answers),
                    decided_at,
                    approval_id,
                ),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Approval not found: {approval_id}")
        return self._row_to_entity(row)


class PostgresDecisionRepository:
    def __init__(self, db: PostgresDatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: dict[str, Any]) -> Decision:
        alts = _as_list(row["alternatives_considered_json"])
        return Decision(
            id=str(row["id"]),
            artifact_id=str(row["artifact_id"]),
            title=str(row["title"]),
            decision_type=DecisionType(str(row["decision_type"])),
            selected_option=str(row["selected_option"]),
            alternatives_considered=[str(a) for a in alts],
            rationale=str(row["rationale"]),
            created_at=ts_iso(row["created_at"]),
        )

    def create(self, decision: Decision) -> Decision:
        with self._db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO decisions (
                    id, artifact_id, title, decision_type, selected_option,
                    alternatives_considered_json, rationale, created_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    decision.id,
                    decision.artifact_id,
                    decision.title,
                    decision.decision_type.value,
                    decision.selected_option,
                    Jsonb(decision.alternatives_considered),
                    decision.rationale,
                    decision.created_at,
                ),
            )
        return decision

    def list_by_artifact(self, artifact_id: str) -> list[Decision]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM decisions WHERE artifact_id = %s ORDER BY created_at ASC",
                (artifact_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    def list_by_project(self, project_id: str) -> list[Decision]:
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT d.* FROM decisions d
                JOIN agent_artifacts aa ON aa.id = d.artifact_id
                JOIN agent_executions ae ON ae.id = aa.execution_id
                JOIN analysis_runs ar ON ar.id = ae.run_id
                WHERE ar.project_id = %s
                ORDER BY d.created_at ASC
                """,
                (project_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]
