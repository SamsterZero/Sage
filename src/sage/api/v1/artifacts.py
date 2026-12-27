"""Artifact and approval REST endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from sage.api.deps import get_analysis_service, get_export_service, verify_api_key
from sage.domain.entities import AgentArtifact, Approval
from sage.domain.enums import ApprovalStatus
from sage.services.analysis_service import AnalysisService
from sage.services.export_service import ExportFormat, ExportService

router = APIRouter(
    tags=["artifacts", "approvals"],
    dependencies=[Depends(verify_api_key)],
)


class ReviseArtifactRequest(BaseModel):
    content: dict[str, Any]


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalStatus
    reviewer_notes: str | None = None
    clarification_answers: dict[str, str] = Field(default_factory=dict)


@router.get("/artifacts/{artifact_id}", response_model=AgentArtifact)
def get_artifact(
    artifact_id: str,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AgentArtifact:
    return svc.get_artifact(artifact_id)


@router.get("/artifacts/{artifact_id}/export")
def export_artifact(
    artifact_id: str,
    svc: Annotated[ExportService, Depends(get_export_service)],
    format: Annotated[ExportFormat, Query()] = "json",
) -> Response:
    if format == "markdown":
        md = svc.export_artifact_markdown(artifact_id)
        return PlainTextResponse(content=md, media_type="text/markdown; charset=utf-8")
    payload = svc.export_artifact_json(artifact_id)
    return JSONResponse(content=payload)


@router.post("/artifacts/{artifact_id}/revise", response_model=AgentArtifact)
def revise_artifact(
    artifact_id: str,
    body: ReviseArtifactRequest,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> AgentArtifact:
    return svc.revise_artifact(artifact_id=artifact_id, content=body.content)


@router.post("/approvals/{approval_id}/decide", response_model=Approval)
def decide_approval(
    approval_id: str,
    body: ApprovalDecisionRequest,
    svc: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> Approval:
    return svc.submit_approval(
        approval_id=approval_id,
        decision=body.decision,
        reviewer_notes=body.reviewer_notes,
        clarification_answers=body.clarification_answers,
    )
