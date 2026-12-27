"""Source ingestion and FTS5 search REST endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel, Field

from sage.api.deps import get_source_service, verify_api_key
from sage.domain.entities import Source, SourceChunk, SourceSearchHit
from sage.domain.enums import SourceType
from sage.services.source_service import SourceService

router = APIRouter(
    tags=["sources"],
    dependencies=[Depends(verify_api_key)],
)


class ManualSourceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)


class IngestSourceResponse(BaseModel):
    source: Source
    chunk_count: int


@router.get("/projects/{project_id}/sources", response_model=list[Source])
def list_sources(
    project_id: str,
    svc: Annotated[SourceService, Depends(get_source_service)],
) -> list[Source]:
    return svc.list_by_project(project_id)


@router.post(
    "/projects/{project_id}/sources/manual",
    response_model=IngestSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_manual_source(
    project_id: str,
    body: ManualSourceRequest,
    svc: Annotated[SourceService, Depends(get_source_service)],
) -> IngestSourceResponse:
    source, chunks = svc.ingest_manual(project_id=project_id, name=body.name, text=body.content)
    return IngestSourceResponse(source=source, chunk_count=len(chunks))


@router.post(
    "/projects/{project_id}/sources/upload",
    response_model=IngestSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_source_file(
    project_id: str,
    svc: Annotated[SourceService, Depends(get_source_service)],
    file: Annotated[UploadFile, File()],
    source_type: Annotated[SourceType | None, Form()] = None,
    name: Annotated[str | None, Form()] = None,
) -> IngestSourceResponse:
    raw = await file.read()
    source, chunks = svc.ingest_file(
        project_id=project_id,
        filename=file.filename or "upload.bin",
        raw=raw,
        source_type=source_type,
        name=name,
    )
    return IngestSourceResponse(source=source, chunk_count=len(chunks))


@router.get("/projects/{project_id}/sources/search", response_model=list[SourceSearchHit])
def search_project_sources(
    project_id: str,
    q: Annotated[str, Query(min_length=1)],
    svc: Annotated[SourceService, Depends(get_source_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[SourceSearchHit]:
    return svc.search(project_id=project_id, query=q, limit=limit)


@router.get("/sources/{source_id}", response_model=Source)
def get_source(
    source_id: str,
    svc: Annotated[SourceService, Depends(get_source_service)],
) -> Source:
    return svc.get(source_id)


@router.get("/sources/{source_id}/chunks", response_model=list[SourceChunk])
def list_source_chunks(
    source_id: str,
    svc: Annotated[SourceService, Depends(get_source_service)],
) -> list[SourceChunk]:
    return svc.list_chunks(source_id)


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(
    source_id: str,
    svc: Annotated[SourceService, Depends(get_source_service)],
) -> None:
    svc.delete(source_id)
