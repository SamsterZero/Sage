"""SQLite repositories for analysis runs, executions, artifacts, approvals, and decisions."""

from __future__ import annotations

import json
import sqlite3
from typing import cast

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
from sage.storage.sqlite.connection import DatabaseManager
from sage.storage.sqlite.repos import translate_integrity_error


class SQLiteAnalysisRunRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> AnalysisRun:
        return AnalysisRun(
            id=row["id"],
            project_id=row["project_id"],
            status=RunStatus(row["status"]),
            current_stage=AnalysisStage(row["current_stage"]),
            auto_advance=bool(row["auto_advance"]),
            model_config_id=row["model_config_id"],
            error_message=row["error_message"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, run: AnalysisRun) -> AnalysisRun:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO analysis_runs (
                        id, project_id, status, current_stage, auto_advance,
                        model_config_id, error_message, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run.id,
                        run.project_id,
                        run.status.value,
                        run.current_stage.value,
                        int(run.auto_advance),
                        run.model_config_id,
                        run.error_message,
                        run.created_at,
                        run.updated_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "AnalysisRun") from exc
        return run

    def get(self, run_id: str) -> AnalysisRun | None:
        with self._db.session() as conn:
            row = conn.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
            return self._row_to_entity(row) if row else None

    def list_by_project(self, project_id: str) -> list[AnalysisRun]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM analysis_runs WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def claim_next_queued(self) -> AnalysisRun | None:
        """Atomically claim the oldest queued AnalysisRun for sequential worker execution."""
        with self._db.session() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT * FROM analysis_runs
                WHERE status = 'queued'
                ORDER BY created_at ASC
                LIMIT 1
                """
            ).fetchone()
            if row is None:
                return None
            ts = utc_now_iso()
            cur = conn.execute(
                """
                UPDATE analysis_runs
                SET status = 'running', updated_at = ?
                WHERE id = ? AND status = 'queued'
                """,
                (ts, row["id"]),
            )
            if cur.rowcount == 0:
                return None
            claimed = self._row_to_entity(row)
            return claimed.model_copy(update={"status": RunStatus.RUNNING, "updated_at": ts})

    def update_state(
        self,
        run_id: str,
        status: RunStatus,
        current_stage: AnalysisStage,
        error_message: str | None = None,
    ) -> AnalysisRun:
        ts = utc_now_iso()
        with self._db.session() as conn:
            cur = conn.execute(
                """
                UPDATE analysis_runs
                SET status = ?, current_stage = ?, error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (status.value, current_stage.value, error_message, ts, run_id),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"AnalysisRun not found: {run_id}")
            row = conn.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
            assert row is not None
            return self._row_to_entity(row)


class SQLiteAgentExecutionRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> AgentExecution:
        return AgentExecution(
            id=row["id"],
            run_id=row["run_id"],
            agent_name=AgentName(row["agent_name"]),
            stage=AnalysisStage(row["stage"]),
            attempt=row["attempt"],
            status=ExecutionStatus(row["status"]),
            model_snapshot=json.loads(row["model_snapshot_json"]),
            prompt_tokens=row["prompt_tokens"],
            completion_tokens=row["completion_tokens"],
            duration_ms=row["duration_ms"],
            error_message=row["error_message"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
        )

    def create(self, execution: AgentExecution, input_artifact_ids: list[str]) -> AgentExecution:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO agent_executions (
                        id, run_id, agent_name, stage, attempt, status,
                        model_snapshot_json, prompt_tokens, completion_tokens,
                        duration_ms, error_message, started_at, finished_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        execution.id,
                        execution.run_id,
                        execution.agent_name.value,
                        execution.stage.value,
                        execution.attempt,
                        execution.status.value,
                        json.dumps(execution.model_snapshot),
                        execution.prompt_tokens,
                        execution.completion_tokens,
                        execution.duration_ms,
                        execution.error_message,
                        execution.started_at,
                        execution.finished_at,
                    ),
                )
                for art_id in input_artifact_ids:
                    conn.execute(
                        """
                        INSERT INTO agent_execution_inputs (execution_id, artifact_id)
                        VALUES (?, ?)
                        """,
                        (execution.id, art_id),
                    )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "AgentExecution") from exc
        return execution

    def get(self, execution_id: str) -> AgentExecution | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM agent_executions WHERE id = ?", (execution_id,)
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def list_by_run(self, run_id: str) -> list[AgentExecution]:
        with self._db.session() as conn:
            rows = conn.execute(
                """
                SELECT * FROM agent_executions
                WHERE run_id = ?
                ORDER BY started_at ASC, attempt ASC
                """,
                (run_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def list_input_artifact_ids(self, execution_id: str) -> list[str]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT artifact_id FROM agent_execution_inputs WHERE execution_id = ?",
                (execution_id,),
            ).fetchall()
            return [str(r["artifact_id"]) for r in rows]

    def update(self, execution: AgentExecution) -> AgentExecution:
        with self._db.session() as conn:
            cur = conn.execute(
                """
                UPDATE agent_executions
                SET status = ?, prompt_tokens = ?, completion_tokens = ?,
                    duration_ms = ?, error_message = ?, finished_at = ?
                WHERE id = ?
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


class SQLiteAgentArtifactRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> AgentArtifact:
        return AgentArtifact(
            id=row["id"],
            execution_id=row["execution_id"],
            artifact_type=ArtifactType(row["artifact_type"]),
            version=row["version"],
            parent_artifact_id=row["parent_artifact_id"],
            created_by=ArtifactCreator(row["created_by"]),
            schema_version=row["schema_version"],
            content=json.loads(row["content_json"]),
            status=ArtifactStatus(row["status"]),
            created_at=row["created_at"],
        )

    def create(self, artifact: AgentArtifact) -> AgentArtifact:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO agent_artifacts (
                        id, execution_id, artifact_type, version, parent_artifact_id,
                        created_by, schema_version, content_json, status, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        artifact.id,
                        artifact.execution_id,
                        artifact.artifact_type.value,
                        artifact.version,
                        artifact.parent_artifact_id,
                        artifact.created_by.value,
                        artifact.schema_version,
                        json.dumps(artifact.content),
                        artifact.status.value,
                        artifact.created_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "AgentArtifact") from exc
        return artifact

    def get(self, artifact_id: str) -> AgentArtifact | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM agent_artifacts WHERE id = ?", (artifact_id,)
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def list_by_run(self, run_id: str) -> list[AgentArtifact]:
        with self._db.session() as conn:
            rows = conn.execute(
                """
                SELECT aa.*
                FROM agent_artifacts aa
                JOIN agent_executions ae ON ae.id = aa.execution_id
                WHERE ae.run_id = ?
                ORDER BY aa.created_at ASC, aa.version ASC
                """,
                (run_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def list_by_project(self, project_id: str) -> list[AgentArtifact]:
        with self._db.session() as conn:
            rows = conn.execute(
                """
                SELECT aa.*
                FROM agent_artifacts aa
                JOIN agent_executions ae ON ae.id = aa.execution_id
                JOIN analysis_runs ar ON ar.id = ae.run_id
                WHERE ar.project_id = ?
                ORDER BY aa.created_at DESC, aa.version DESC
                """,
                (project_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def get_latest_for_run_stage(self, run_id: str, stage: AnalysisStage) -> AgentArtifact | None:
        with self._db.session() as conn:
            row = conn.execute(
                """
                SELECT aa.*
                FROM agent_artifacts aa
                JOIN agent_executions ae ON ae.id = aa.execution_id
                WHERE ae.run_id = ? AND ae.stage = ? AND aa.status != 'superseded'
                ORDER BY aa.created_at DESC, aa.version DESC
                LIMIT 1
                """,
                (run_id, stage.value),
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def next_version(self, execution_id: str, artifact_type: str) -> int:
        with self._db.session() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(MAX(version), 0) + 1 AS next_ver
                FROM agent_artifacts
                WHERE execution_id = ? AND artifact_type = ?
                """,
                (execution_id, artifact_type),
            ).fetchone()
            return int(row["next_ver"]) if row else 1

    def update_status(self, artifact_id: str, status: ArtifactStatus) -> AgentArtifact:
        with self._db.session() as conn:
            cur = conn.execute(
                "UPDATE agent_artifacts SET status = ? WHERE id = ?",
                (status.value, artifact_id),
            )
            if cur.rowcount == 0:
                raise NotFoundError(f"AgentArtifact not found: {artifact_id}")
            row = conn.execute(
                "SELECT * FROM agent_artifacts WHERE id = ?", (artifact_id,)
            ).fetchone()
            assert row is not None
            return self._row_to_entity(row)


class SQLiteApprovalRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> Approval:
        return Approval(
            id=row["id"],
            artifact_id=row["artifact_id"],
            status=ApprovalStatus(row["status"]),
            reviewer_notes=row["reviewer_notes"],
            clarification_answers=cast(
                dict[str, str], json.loads(row["clarification_answers_json"])
            ),
            decided_at=row["decided_at"],
            created_at=row["created_at"],
        )

    def create(self, approval: Approval) -> Approval:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO approvals (
                        id, artifact_id, status, reviewer_notes,
                        clarification_answers_json, decided_at, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        approval.id,
                        approval.artifact_id,
                        approval.status.value,
                        approval.reviewer_notes,
                        json.dumps(approval.clarification_answers),
                        approval.decided_at,
                        approval.created_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Approval") from exc
        return approval

    def get(self, approval_id: str) -> Approval | None:
        with self._db.session() as conn:
            row = conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
            return self._row_to_entity(row) if row else None

    def get_pending_for_artifact(self, artifact_id: str) -> Approval | None:
        with self._db.session() as conn:
            row = conn.execute(
                "SELECT * FROM approvals WHERE artifact_id = ? AND status = 'pending' LIMIT 1",
                (artifact_id,),
            ).fetchone()
            return self._row_to_entity(row) if row else None

    def list_by_artifact(self, artifact_id: str) -> list[Approval]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE artifact_id = ? ORDER BY created_at ASC",
                (artifact_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def list_by_run(self, run_id: str) -> list[Approval]:
        with self._db.session() as conn:
            rows = conn.execute(
                """
                SELECT ap.*
                FROM approvals ap
                JOIN agent_artifacts aa ON aa.id = ap.artifact_id
                JOIN agent_executions ae ON ae.id = aa.execution_id
                WHERE ae.run_id = ?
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
        with self._db.session() as conn:
            cur = conn.execute(
                """
                UPDATE approvals
                SET status = ?, reviewer_notes = ?, clarification_answers_json = ?, decided_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (
                    status.value,
                    reviewer_notes,
                    json.dumps(clarification_answers),
                    decided_at,
                    approval_id,
                ),
            )
            if cur.rowcount == 0:
                existing = conn.execute(
                    "SELECT id FROM approvals WHERE id = ?", (approval_id,)
                ).fetchone()
                if existing is None:
                    raise NotFoundError(f"Approval not found: {approval_id}")
                raise ConflictError(f"Approval {approval_id} is no longer pending")
            row = conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
            assert row is not None
            return self._row_to_entity(row)


class SQLiteDecisionRepository:
    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> Decision:
        return Decision(
            id=row["id"],
            artifact_id=row["artifact_id"],
            title=row["title"],
            decision_type=DecisionType(row["decision_type"]),
            selected_option=row["selected_option"],
            alternatives_considered=cast(
                list[str], json.loads(row["alternatives_considered_json"])
            ),
            rationale=row["rationale"],
            created_at=row["created_at"],
        )

    def create(self, decision: Decision) -> Decision:
        try:
            with self._db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO decisions (
                        id, artifact_id, title, decision_type, selected_option,
                        alternatives_considered_json, rationale, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        decision.id,
                        decision.artifact_id,
                        decision.title,
                        decision.decision_type.value,
                        decision.selected_option,
                        json.dumps(decision.alternatives_considered),
                        decision.rationale,
                        decision.created_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise translate_integrity_error(exc, "Decision") from exc
        return decision

    def list_by_artifact(self, artifact_id: str) -> list[Decision]:
        with self._db.session() as conn:
            rows = conn.execute(
                "SELECT * FROM decisions WHERE artifact_id = ? ORDER BY created_at ASC",
                (artifact_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]

    def list_by_project(self, project_id: str) -> list[Decision]:
        with self._db.session() as conn:
            rows = conn.execute(
                """
                SELECT d.*
                FROM decisions d
                JOIN agent_artifacts aa ON aa.id = d.artifact_id
                JOIN agent_executions ae ON ae.id = aa.execution_id
                JOIN analysis_runs ar ON ar.id = ae.run_id
                WHERE ar.project_id = ?
                ORDER BY d.created_at DESC
                """,
                (project_id,),
            ).fetchall()
            return [self._row_to_entity(r) for r in rows]
