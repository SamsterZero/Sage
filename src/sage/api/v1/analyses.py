"""Analysis run REST endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from sage.api.deps import get_analysis_service, verify_api_key
from sage.domain.entities import AgentArtifact, AgentExecution, AnalysisRun, Approval
from sage.domain.enums import AnalysisStage
from sage.services.analysis_service import AnalysisService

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


@router.post("/analyses/{run_id}/cancel", response_model=AnalysisRun)
def cancel_analysis(
    run_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AnalysisRun:
    return svc.cancel_run(run_id)


@router.post("/analyses/{run_id}/rollback", response_model=AnalysisRun)
def rollback_analysis(
    run_id: str,
    body: RollbackRequest,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AnalysisRun:
    return svc.rollback_to_stage(run_id, body.target_stage)
