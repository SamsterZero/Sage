"""Analysis run REST endpoints."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Annotated

import anyio
from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from sage.api.deps import get_analysis_service, verify_api_key
from sage.domain.entities import AgentArtifact, AgentExecution, AnalysisRun, Approval
from sage.domain.enums import AnalysisStage, RunStatus
from sage.services.analysis_service import AnalysisService

_STREAM_POLL_INTERVAL_SECONDS = 1.0
_STREAM_KEEPALIVE_TICKS = 15
_ACTIVE_RUN_STATUSES = {RunStatus.QUEUED, RunStatus.RUNNING}

router = APIRouter(
    tags=["analyses"],
    dependencies=[Depends(verify_api_key)],
)


class StartAnalysisRequest(BaseModel):
    model_config_id: str | None = None
    auto_advance: bool = False


class RollbackRequest(BaseModel):
    target_stage: AnalysisStage


@router.post(
    "/projects/{project_id}/analyses",
    response_model=AnalysisRun,
    status_code=status.HTTP_201_CREATED,
)
def start_analysis(
    project_id: str,
    body: StartAnalysisRequest,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AnalysisRun:
    return svc.start_run(
        project_id=project_id,
        model_config_id=body.model_config_id,
        auto_advance=body.auto_advance,
    )


@router.get("/projects/{project_id}/analyses", response_model=list[AnalysisRun])
def list_project_analyses(
    project_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> list[AnalysisRun]:
    return svc.list_runs(project_id)


@router.get("/analyses/{run_id}", response_model=AnalysisRun)
def get_analysis(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AnalysisRun:
    return svc.get_run(run_id)


@router.get("/analyses/{run_id}/executions", response_model=list[AgentExecution])
def list_run_executions(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> list[AgentExecution]:
    return svc.list_executions(run_id)


@router.get("/analyses/{run_id}/artifacts", response_model=list[AgentArtifact])
def list_run_artifacts(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> list[AgentArtifact]:
    return svc.list_artifacts_by_run(run_id)


@router.get("/analyses/{run_id}/approvals", response_model=list[Approval])
def list_run_approvals(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> list[Approval]:
    return svc.list_approvals_by_run(run_id)


@router.get("/analyses/{run_id}/stream")
async def stream_analysis(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> StreamingResponse:
    """Stream run, execution, artifact, and approval updates over Server-Sent Events."""
    # Validate existence eagerly so unknown run_id returns 404 instead of an empty stream.
    svc.get_run(run_id)

    def _load_snapshot() -> tuple[RunStatus, str]:
        run = svc.get_run(run_id)
        executions = svc.list_executions(run_id)
        artifacts = svc.list_artifacts_by_run(run_id)
        approvals = svc.list_approvals_by_run(run_id)
        payload = {
            "run": run.model_dump(mode="json"),
            "executions": [e.model_dump(mode="json") for e in executions],
            "artifacts": [a.model_dump(mode="json") for a in artifacts],
            "approvals": [ap.model_dump(mode="json") for ap in approvals],
        }
        return run.status, json.dumps(payload, separators=(",", ":"), sort_keys=True)

    async def event_generator() -> AsyncGenerator[str, None]:
        last_payload: str | None = None
        idle_ticks = 0
        try:
            while True:
                run_status, serialized = await anyio.to_thread.run_sync(_load_snapshot)
                if serialized != last_payload:
                    last_payload = serialized
                    idle_ticks = 0
                    yield f"event: snapshot\ndata: {serialized}\n\n"
                else:
                    idle_ticks += 1
                    if idle_ticks >= _STREAM_KEEPALIVE_TICKS:
                        idle_ticks = 0
                        yield ": keepalive\n\n"

                if run_status not in _ACTIVE_RUN_STATUSES:
                    break
                await asyncio.sleep(_STREAM_POLL_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            return

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/analyses/{run_id}/cancel", response_model=AnalysisRun)
def cancel_analysis(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AnalysisRun:
    return svc.cancel_run(run_id)


@router.post("/analyses/{run_id}/retry", response_model=AnalysisRun)
def retry_analysis(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AnalysisRun:
    return svc.retry_run(run_id)


@router.post("/analyses/{run_id}/rollback", response_model=AnalysisRun)
def rollback_analysis(
    run_id: str,
    body: RollbackRequest,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AnalysisRun:
    return svc.rollback_to_stage(run_id, body.target_stage)
