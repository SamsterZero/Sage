"""Deterministic agent execution runner with retries, Pydantic validation, and history."""

from __future__ import annotations

import json
import re
from typing import Any, cast

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from sage.agents.base import AgentContext, BaseAgent
from sage.core.exceptions import ProviderError, StorageError, ValidationError
from sage.core.logging import get_logger
from sage.core.security import new_id, utc_now_iso
from sage.domain.contracts import SourceReference
from sage.domain.entities import (
    AgentArtifact,
    AgentExecution,
    AnalysisRun,
    Approval,
    ModelConfiguration,
)
from sage.domain.enums import (
    AnalysisStage,
    ApprovalStatus,
    ArtifactCreator,
    ArtifactStatus,
    ExecutionStatus,
    ProviderType,
    RunStatus,
)
from sage.harness.state_machine import next_stage
from sage.providers.base import LLMMessage, ModelProvider
from sage.providers.ollama import get_configured_thinking_mode, resolve_ollama_thinking_mode
from sage.storage.repositories import (
    AgentArtifactRepository,
    AgentExecutionRepository,
    AnalysisRunRepository,
    ApprovalRepository,
)

_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)
_logger = get_logger("harness.runner")


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from raw model output, stripping optional code fences."""
    text = raw_text.strip()
    match = _FENCE_RE.search(text)
    if match:
        text = match.group(1).strip()
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        raise ValidationError(f"Model output is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValidationError("Model output JSON must be an object")
    return cast(dict[str, Any], parsed)


def _iter_source_references(value: object) -> list[SourceReference]:
    refs: list[SourceReference] = []
    if isinstance(value, SourceReference):
        refs.append(value)
    elif isinstance(value, BaseModel):
        for field_name in type(value).model_fields:
            refs.extend(_iter_source_references(getattr(value, field_name)))
    elif isinstance(value, list):
        for item in cast(list[object], value):
            refs.extend(_iter_source_references(item))
    return refs


def validate_source_references(validated: BaseModel, context: AgentContext) -> None:
    """Reject fabricated or mismatched SourceReference entries against supplied chunks."""
    refs = _iter_source_references(validated)
    if not refs:
        return

    source_name_by_id = {s.id: s.name for s in context.sources}
    valid_chunks: dict[tuple[str, int], str] = {
        (chunk.source_id, chunk.id): source_name_by_id.get(chunk.source_id, "unknown")
        for chunk in context.chunks
        if chunk.id is not None
    }

    for ref in refs:
        key = (ref.source_id, ref.chunk_id)
        expected_name = valid_chunks.get(key)
        if expected_name is None:
            raise ValidationError(
                f"Invalid source reference: source_id={ref.source_id!r}, "
                f"chunk_id={ref.chunk_id} was not provided in context"
            )
        if ref.source_name != expected_name:
            raise ValidationError(
                f"Mismatched source_name for source_id={ref.source_id!r}, "
                f"chunk_id={ref.chunk_id}: expected {expected_name!r}, got {ref.source_name!r}"
            )


class HarnessRunner:
    """Executes one agent stage deterministically with retries and approval gating."""

    def __init__(
        self,
        runs: AnalysisRunRepository,
        executions: AgentExecutionRepository,
        artifacts: AgentArtifactRepository,
        approvals: ApprovalRepository,
        max_attempts: int = 3,
    ) -> None:
        self._runs = runs
        self._executions = executions
        self._artifacts = artifacts
        self._approvals = approvals
        self._max_attempts = max(1, max_attempts)

    def execute_stage(
        self,
        run: AnalysisRun,
        agent: BaseAgent,
        context: AgentContext,
        provider: ModelProvider,
        model_config: ModelConfiguration,
    ) -> AgentArtifact:
        input_ids = [a.id for a in context.input_artifacts]
        base_request = agent.build_request(context)
        structured_output = base_request.json_schema is not None or base_request.force_json
        if model_config.provider_type == ProviderType.OLLAMA:
            configured_thinking_mode = get_configured_thinking_mode(model_config)
            effective_thinking_mode, _ = resolve_ollama_thinking_mode(
                model_config,
                structured_output=structured_output,
            )
        else:
            configured_thinking_mode = "unsupported"
            effective_thinking_mode = "unsupported"
        model_snapshot: dict[str, Any] = {
            "id": model_config.id,
            "name": model_config.name,
            "provider_type": model_config.provider_type.value,
            "runtime_mode": model_config.runtime_mode.value,
            "endpoint": model_config.endpoint,
            "model_identifier": model_config.model_identifier,
            "context_window": model_config.context_window,
            "generation_params": model_config.generation_params,
            "thinking_mode": configured_thinking_mode,
            "effective_thinking_mode": effective_thinking_mode,
        }
        last_error = "Unknown execution failure"

        for attempt in range(1, self._max_attempts + 1):
            exec_id = new_id()
            started_at = utc_now_iso()
            execution = AgentExecution(
                id=exec_id,
                run_id=run.id,
                agent_name=agent.agent_name,
                stage=agent.stage,
                attempt=attempt,
                status=ExecutionStatus.RUNNING,
                model_snapshot=model_snapshot,
                started_at=started_at,
            )
            self._executions.create(execution, input_artifact_ids=input_ids)

            request = base_request
            if attempt > 1:
                repair_note = (
                    f"Your previous response failed validation with error: {last_error}. "
                    "Return ONLY a single valid JSON object matching the required schema."
                )
                request = base_request.model_copy(
                    update={
                        "messages": [
                            *base_request.messages,
                            LLMMessage(role="user", content=repair_note),
                        ]
                    }
                )

            try:
                response = provider.generate(request)
                raw_dict = extract_json_object(response.content)
                validated = agent.output_model.model_validate(raw_dict)
                validate_source_references(validated, context)

                finished_at = utc_now_iso()
                self._executions.update(
                    execution.model_copy(
                        update={
                            "status": ExecutionStatus.SUCCEEDED,
                            "prompt_tokens": response.prompt_tokens,
                            "completion_tokens": response.completion_tokens,
                            "duration_ms": response.duration_ms,
                            "finished_at": finished_at,
                        }
                    )
                )

                artifact_status = (
                    ArtifactStatus.APPROVED if run.auto_advance else ArtifactStatus.PENDING_APPROVAL
                )
                artifact = self._artifacts.create_next_version(
                    AgentArtifact(
                        id=new_id(),
                        execution_id=exec_id,
                        artifact_type=agent.artifact_type,
                        version=1,
                        parent_artifact_id=None,
                        created_by=ArtifactCreator.AGENT,
                        schema_version=str(getattr(validated, "schema_version", "1.0")),
                        content=validated.model_dump(mode="json"),
                        status=artifact_status,
                        created_at=finished_at,
                    )
                )

                if not run.auto_advance:
                    self._approvals.create(
                        Approval(
                            id=new_id(),
                            artifact_id=artifact.id,
                            status=ApprovalStatus.PENDING,
                            created_at=finished_at,
                        )
                    )
                    self._runs.update_state(run.id, RunStatus.AWAITING_APPROVAL, run.current_stage)
                else:
                    nxt = next_stage(run.current_stage)
                    if nxt is None or nxt == AnalysisStage.FINAL_REVIEW:
                        self._runs.update_state(
                            run.id, RunStatus.COMPLETED, AnalysisStage.FINAL_REVIEW
                        )
                    else:
                        self._runs.update_state(run.id, RunStatus.QUEUED, nxt)

                return artifact

            except (StorageError, ValidationError, PydanticValidationError) as exc:
                last_error = str(exc)
                _logger.warning(
                    "Agent execution attempt failed",
                    extra={
                        "extra_data": {
                            "run_id": run.id,
                            "stage": run.current_stage.value,
                            "attempt": attempt,
                            "error": last_error,
                        }
                    },
                )
                self._executions.update(
                    execution.model_copy(
                        update={
                            "status": ExecutionStatus.FAILED,
                            "error_message": last_error,
                            "finished_at": utc_now_iso(),
                        }
                    )
                )
                if isinstance(exc, ProviderError) and not exc.retryable:
                    self._runs.update_state(
                        run.id,
                        RunStatus.FAILED,
                        run.current_stage,
                        error_message=f"Provider error ({exc.error_kind}): {last_error}",
                    )
                    raise

        self._runs.update_state(
            run.id,
            RunStatus.FAILED,
            run.current_stage,
            error_message=(
                f"Stage {run.current_stage.value} failed after "
                f"{self._max_attempts} attempts: {last_error}"
            ),
        )
        raise ValidationError(last_error)
