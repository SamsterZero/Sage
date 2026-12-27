"""Problem-first intake REST endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pydantic import BaseModel

from sage.api.deps import get_problem_service, verify_api_key
from sage.domain.entities import AnalysisRun, Project, Source, Workspace
from sage.services.problem_service import ProblemService, UploadedFilePayload

router = APIRouter(
    prefix="/problems",
    tags=["problems"],
    dependencies=[Depends(verify_api_key)],
)


class FileOutcomeResponse(BaseModel):
    filename: str
    status: str
    source: Source | None = None
    detail: str | None = None


class ProblemCreateResponse(BaseModel):
    workspace: Workspace
    project: Project
    sources: list[Source]
    file_outcomes: list[FileOutcomeResponse]
    run: AnalysisRun | None = None


@router.post("", response_model=ProblemCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_problem(
    svc: Annotated[ProblemService, Depends(get_problem_service)],
    title: Annotated[str | None, Form()] = None,
    description: Annotated[str | None, Form()] = None,
    workspace_id: Annotated[str | None, Form()] = None,
    client_id: Annotated[str | None, Form()] = None,
    model_config_id: Annotated[str | None, Form()] = None,
    auto_advance: Annotated[bool, Form()] = False,
    start_analysis: Annotated[bool, Form()] = True,
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> ProblemCreateResponse:
    payloads: list[UploadedFilePayload] = []
    for f in files or []:
        raw = await f.read()
        payloads.append(UploadedFilePayload(filename=f.filename or "document.txt", content=raw))

    result = svc.create_problem(
        title=title,
        description=description,
        files=payloads,
        workspace_id=workspace_id,
        client_id=client_id,
        model_config_id=model_config_id,
        auto_advance=auto_advance,
        start_analysis=start_analysis,
    )
    return ProblemCreateResponse(
        workspace=result.workspace,
        project=result.project,
        sources=result.sources,
        file_outcomes=[
            FileOutcomeResponse(
                filename=o.filename,
                status=o.status,
                source=o.source,
                detail=o.detail,
            )
            for o in result.file_outcomes
        ],
        run=result.run,
    )
