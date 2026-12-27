"""Problem-first intake service coordinating workspace, project, sources, and run."""

from __future__ import annotations

from dataclasses import dataclass

from sage.core.exceptions import ConflictError, ValidationError
from sage.domain.entities import AnalysisRun, Project, Source, Workspace
from sage.services.analysis_service import AnalysisService
from sage.services.source_service import SourceService
from sage.services.workspace_service import ProjectService, WorkspaceService


@dataclass(frozen=True)
class UploadedFilePayload:
    filename: str
    content: bytes


@dataclass(frozen=True)
class ProblemFileOutcome:
    filename: str
    status: str  # "ingested" | "duplicate" | "error"
    source: Source | None = None
    detail: str | None = None


@dataclass(frozen=True)
class ProblemIntakeResult:
    workspace: Workspace
    project: Project
    sources: list[Source]
    file_outcomes: list[ProblemFileOutcome]
    run: AnalysisRun | None


def _derive_title(
    title: str | None,
    description: str | None,
    files: list[UploadedFilePayload],
) -> str:
    if title and title.strip():
        return title.strip()[:160]
    if description and description.strip():
        first_line = description.strip().splitlines()[0].strip("# ").strip()
        if first_line:
            return first_line[:120]
    if files:
        return files[0].filename.rsplit(".", 1)[0][:120] or "Untitled Problem"
    return "Untitled Problem"


class ProblemService:
    """Creates a problem project, ingests evidence, and optionally queues analysis."""

    def __init__(
        self,
        workspaces: WorkspaceService,
        projects: ProjectService,
        sources: SourceService,
        analyses: AnalysisService,
    ) -> None:
        self._workspaces = workspaces
        self._projects = projects
        self._sources = sources
        self._analyses = analyses

    def _resolve_workspace(self, workspace_id: str | None) -> Workspace:
        if workspace_id:
            return self._workspaces.get(workspace_id)
        existing = self._workspaces.list_all()
        personal = next((w for w in existing if w.is_personal), None)
        if personal is not None:
            return personal
        if existing:
            return existing[0]
        return self._workspaces.create(name="Personal", slug="personal", is_personal=True)

    def create_problem(
        self,
        title: str | None = None,
        description: str | None = None,
        files: list[UploadedFilePayload] | None = None,
        workspace_id: str | None = None,
        client_id: str | None = None,
        model_config_id: str | None = None,
        auto_advance: bool = False,
        start_analysis: bool = True,
    ) -> ProblemIntakeResult:
        file_list = files or []
        desc_clean = (description or "").strip()
        if not desc_clean and not file_list:
            raise ValidationError(
                "Provide a problem description or at least one supporting document"
            )

        workspace = self._resolve_workspace(workspace_id)
        resolved_title = _derive_title(title, desc_clean, file_list)
        project = self._projects.create(
            workspace_id=workspace.id,
            name=resolved_title,
            client_id=client_id or None,
            description=desc_clean[:500] if desc_clean else None,
        )

        ingested_sources: list[Source] = []
        outcomes: list[ProblemFileOutcome] = []

        if desc_clean:
            src, _ = self._sources.ingest_manual(
                project_id=project.id,
                name="Problem Description",
                text=desc_clean,
            )
            ingested_sources.append(src)
            outcomes.append(
                ProblemFileOutcome(filename="Problem Description", status="ingested", source=src)
            )

        for item in file_list:
            try:
                src, _ = self._sources.ingest_file(
                    project_id=project.id,
                    filename=item.filename,
                    raw=item.content,
                )
                ingested_sources.append(src)
                outcomes.append(
                    ProblemFileOutcome(filename=item.filename, status="ingested", source=src)
                )
            except ConflictError as exc:
                outcomes.append(
                    ProblemFileOutcome(filename=item.filename, status="duplicate", detail=str(exc))
                )
            except ValidationError as exc:
                outcomes.append(
                    ProblemFileOutcome(filename=item.filename, status="error", detail=str(exc))
                )

        if not ingested_sources:
            self._projects.delete(project.id)
            errors = "; ".join(o.detail or o.filename for o in outcomes)
            raise ValidationError(f"No sources could be ingested: {errors}")

        run: AnalysisRun | None = None
        if start_analysis:
            run = self._analyses.start_run(
                project_id=project.id,
                model_config_id=model_config_id or None,
                auto_advance=auto_advance,
            )

        return ProblemIntakeResult(
            workspace=workspace,
            project=project,
            sources=ingested_sources,
            file_outcomes=outcomes,
            run=run,
        )
