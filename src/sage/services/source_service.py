"""Source ingestion, deduplication, retrieval, and FTS5 search service."""

from __future__ import annotations

from pathlib import Path

from sage.core.exceptions import ConflictError, NotFoundError, ValidationError
from sage.core.security import new_id, sha256_bytes, utc_now_iso
from sage.domain.entities import Source, SourceChunk, SourceSearchHit
from sage.domain.enums import ProcessingStatus, SourceType
from sage.ingestion.pipeline import ingest_source_bytes
from sage.storage.filestore import FileStore
from sage.storage.repositories import ProjectRepository, SourceRepository

_EXT_TO_SOURCE_TYPE: dict[str, SourceType] = {
    ".md": SourceType.MARKDOWN,
    ".markdown": SourceType.MARKDOWN,
    ".json": SourceType.MOM_JSON,
    ".pdf": SourceType.PDF,
    ".docx": SourceType.DOCX,
    ".txt": SourceType.MANUAL,
}


def infer_source_type(filename: str) -> SourceType:
    ext = Path(filename).suffix.lower()
    if ext not in _EXT_TO_SOURCE_TYPE:
        raise ValidationError(f"Unsupported source file extension: {ext or '(none)'}")
    return _EXT_TO_SOURCE_TYPE[ext]


class SourceService:
    def __init__(
        self,
        repo: SourceRepository,
        project_repo: ProjectRepository,
        filestore: FileStore,
    ) -> None:
        self._repo = repo
        self._projects = project_repo
        self._filestore = filestore

    def _require_project(self, project_id: str) -> None:
        if self._projects.get(project_id) is None:
            raise NotFoundError(f"Project not found: {project_id}")

    def ingest_manual(
        self, project_id: str, name: str, text: str
    ) -> tuple[Source, list[SourceChunk]]:
        raw = text.encode("utf-8")
        return self._ingest(
            project_id=project_id,
            name=name.strip() or "Problem Description",
            filename="manual_input.txt",
            raw=raw,
            source_type=SourceType.MANUAL,
        )

    def ingest_file(
        self,
        project_id: str,
        filename: str,
        raw: bytes,
        source_type: SourceType | None = None,
        name: str | None = None,
    ) -> tuple[Source, list[SourceChunk]]:
        resolved_type = source_type or infer_source_type(filename)
        display_name = (name or Path(filename).name).strip() or "Uploaded Source"
        return self._ingest(
            project_id=project_id,
            name=display_name,
            filename=Path(filename).name or "upload.bin",
            raw=raw,
            source_type=resolved_type,
        )

    def _ingest(
        self,
        project_id: str,
        name: str,
        filename: str,
        raw: bytes,
        source_type: SourceType,
    ) -> tuple[Source, list[SourceChunk]]:
        self._require_project(project_id)
        if not raw:
            raise ValidationError("Source content cannot be empty")

        content_hash = sha256_bytes(raw)
        existing = self._repo.get_by_hash(project_id, content_hash)
        if existing is not None:
            raise ConflictError(
                f"Duplicate source content in project {project_id} (existing source: {existing.id})"
            )

        ingested = ingest_source_bytes(source_type, raw)
        source_id = new_id()
        rel_path = self._filestore.save_source_bytes(project_id, source_id, filename, raw)

        source = Source(
            id=source_id,
            project_id=project_id,
            name=name,
            source_type=source_type,
            file_path=rel_path,
            content_hash=content_hash,
            processing_status=ProcessingStatus.PROCESSED,
            metadata=ingested.metadata,
            imported_at=utc_now_iso(),
        )
        chunks = [
            SourceChunk(
                source_id=source_id,
                chunk_index=c.chunk_index,
                content=c.content,
                location=c.location,
                token_estimate=c.token_estimate,
            )
            for c in ingested.chunks
        ]

        try:
            return self._repo.create_with_chunks(source, chunks)
        except Exception:
            self._filestore.delete_source_file(rel_path)
            raise

    def get(self, source_id: str) -> Source:
        source = self._repo.get(source_id)
        if source is None:
            raise NotFoundError(f"Source not found: {source_id}")
        return source

    def list_by_project(self, project_id: str) -> list[Source]:
        self._require_project(project_id)
        return self._repo.list_by_project(project_id)

    def list_chunks(self, source_id: str) -> list[SourceChunk]:
        self.get(source_id)
        return self._repo.list_chunks(source_id)

    def search(self, project_id: str, query: str, limit: int = 20) -> list[SourceSearchHit]:
        self._require_project(project_id)
        if limit <= 0 or limit > 100:
            raise ValidationError("limit must be between 1 and 100")
        return self._repo.search_chunks(project_id, query, limit=limit)

    def delete(self, source_id: str) -> None:
        source = self.get(source_id)
        if not self._repo.delete(source_id):
            raise NotFoundError(f"Source not found: {source_id}")
        if source.file_path:
            self._filestore.delete_source_file(source.file_path)
