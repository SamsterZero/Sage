"""Service for integration configurations and external MOM transcript automation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, cast

from sage.core.exceptions import ConflictError, NotFoundError, ValidationError
from sage.core.security import SecretResolver, new_id, sha256_bytes, utc_now_iso
from sage.domain.entities import (
    AnalysisRun,
    IntegrationConfiguration,
    Project,
    Source,
    Workspace,
)
from sage.domain.enums import IntegrationType
from sage.ingestion.parsers.text_parsers import parse_markdown, parse_mom_json
from sage.services.analysis_service import AnalysisService
from sage.services.source_service import SourceService
from sage.storage.repositories import (
    ClientRepository,
    IntegrationConfigRepository,
    ProjectRepository,
    WorkspaceRepository,
)

_FORBIDDEN_CONFIG_CREDENTIAL_KEYS = frozenset(
    {
        "password",
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
        "credential",
        "credentials",
        "secret_value",
    }
)


def _validate_integration_config(value: object) -> None:
    if isinstance(value, dict):
        for k, v in cast(dict[object, object], value).items():
            if str(k).strip().lower() in _FORBIDDEN_CONFIG_CREDENTIAL_KEYS and v not in (
                None,
                "",
            ):
                raise ValidationError(
                    "Store credentials using secret_value or secret_ref instead of config"
                )
            _validate_integration_config(v)
    elif isinstance(value, list):
        for item in cast(list[object], value):
            _validate_integration_config(item)


@dataclass(frozen=True)
class MomIngestResult:
    workspace: Workspace | None
    project: Project
    source: Source
    deduplicated: bool
    run: AnalysisRun | None = None


class IntegrationService:
    def __init__(
        self,
        repo: IntegrationConfigRepository,
        workspaces: WorkspaceRepository,
        projects: ProjectRepository,
        sources: SourceService,
        analyses: AnalysisService,
        secret_resolver: SecretResolver | None = None,
        clients: ClientRepository | None = None,
    ) -> None:
        self._repo = repo
        self._workspaces = workspaces
        self._projects = projects
        self._sources = sources
        self._analyses = analyses
        self._secrets = secret_resolver or SecretResolver()
        self._clients = clients

    def list_by_workspace(self, workspace_id: str) -> list[IntegrationConfiguration]:
        if self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        return self._repo.list_by_workspace(workspace_id)

    def get(self, integration_id: str) -> IntegrationConfiguration:
        cfg = self._repo.get(integration_id)
        if cfg is None:
            raise NotFoundError(f"IntegrationConfiguration not found: {integration_id}")
        return cfg

    def create(
        self,
        workspace_id: str,
        name: str,
        integration_type: IntegrationType,
        config: dict[str, Any] | None = None,
        secret_ref: str | None = None,
        secret_value: str | None = None,
        is_enabled: bool = True,
    ) -> IntegrationConfiguration:
        if self._workspaces.get(workspace_id) is None:
            raise NotFoundError(f"Workspace not found: {workspace_id}")
        cleaned_name = name.strip()
        if not cleaned_name:
            raise ValidationError("Integration name cannot be empty")
        validated_config = config or {}
        _validate_integration_config(validated_config)

        integration_id = new_id()
        owned_ref = f"sage_integration_{integration_id}"
        resolved_ref = secret_ref.strip() if secret_ref and secret_ref.strip() else None
        stored_local = False
        if secret_value is not None and secret_value.strip():
            if resolved_ref is not None and resolved_ref != owned_ref:
                raise ValidationError(
                    "Provide either secret_value or an external secret_ref, not both"
                )
            resolved_ref = owned_ref
            self._secrets.set_local_secret(resolved_ref, secret_value.strip())
            stored_local = True

        ts = utc_now_iso()
        try:
            return self._repo.create(
                IntegrationConfiguration(
                    id=integration_id,
                    workspace_id=workspace_id,
                    name=cleaned_name,
                    integration_type=integration_type,
                    config=validated_config,
                    secret_ref=resolved_ref,
                    is_enabled=is_enabled,
                    created_at=ts,
                    updated_at=ts,
                )
            )
        except Exception:
            if stored_local:
                self._secrets.delete_local_secret(owned_ref)
            raise

    def update(
        self,
        integration_id: str,
        name: str | None = None,
        config: dict[str, Any] | None = None,
        secret_ref: str | None = None,
        secret_value: str | None = None,
        clear_secret: bool = False,
        is_enabled: bool | None = None,
    ) -> IntegrationConfiguration:
        existing = self.get(integration_id)
        new_name = existing.name
        if name is not None:
            cleaned = name.strip()
            if not cleaned:
                raise ValidationError("Integration name cannot be empty")
            new_name = cleaned

        if config is not None:
            _validate_integration_config(config)

        owned_ref = f"sage_integration_{integration_id}"
        new_secret_ref = existing.secret_ref
        had_owned_secret = existing.secret_ref == owned_ref
        prior_secret: str | None = None
        secret_mutated = False

        if clear_secret:
            if had_owned_secret:
                prior_secret = self._secrets.resolve(owned_ref)
                self._secrets.delete_local_secret(owned_ref)
                secret_mutated = True
            new_secret_ref = None
        elif secret_value is not None and secret_value.strip():
            cleaned_ref = secret_ref.strip() if secret_ref and secret_ref.strip() else None
            if cleaned_ref is not None and cleaned_ref != owned_ref:
                raise ValidationError(
                    "Provide either secret_value or an external secret_ref, not both"
                )
            if had_owned_secret:
                prior_secret = self._secrets.resolve(owned_ref)
            self._secrets.set_local_secret(owned_ref, secret_value.strip())
            secret_mutated = True
            new_secret_ref = owned_ref
        elif secret_ref is not None:
            if had_owned_secret and secret_ref.strip() != owned_ref:
                prior_secret = self._secrets.resolve(owned_ref)
                self._secrets.delete_local_secret(owned_ref)
                secret_mutated = True
            new_secret_ref = secret_ref.strip() or None

        updated = existing.model_copy(
            update={
                "name": new_name,
                "config": existing.config if config is None else config,
                "secret_ref": new_secret_ref,
                "is_enabled": existing.is_enabled if is_enabled is None else is_enabled,
                "updated_at": utc_now_iso(),
            }
        )
        try:
            return self._repo.update(updated)
        except Exception:
            if secret_mutated:
                if prior_secret is not None:
                    self._secrets.set_local_secret(owned_ref, prior_secret)
                else:
                    self._secrets.delete_local_secret(owned_ref)
            raise

    def delete(self, integration_id: str) -> None:
        existing = self.get(integration_id)
        owned_ref = f"sage_integration_{integration_id}"
        if existing.secret_ref == owned_ref:
            self._secrets.delete_local_secret(owned_ref)
        if not self._repo.delete(integration_id):
            raise NotFoundError(f"IntegrationConfiguration not found: {integration_id}")

    def _resolve_workspace(self, workspace_id: str | None) -> Workspace:
        if workspace_id:
            ws = self._workspaces.get(workspace_id)
            if ws is None:
                raise NotFoundError(f"Workspace not found: {workspace_id}")
            return ws
        all_ws = self._workspaces.list_all()
        personal = next((w for w in all_ws if w.is_personal), None)
        if personal is not None:
            return personal
        if all_ws:
            return all_ws[0]
        ts = utc_now_iso()
        return self._workspaces.create(
            Workspace(
                id=new_id(),
                name="Personal",
                slug="personal",
                is_personal=True,
                created_at=ts,
                updated_at=ts,
            )
        )

    def ingest_mom_transcript(
        self,
        *,
        transcript_json: dict[str, Any] | None = None,
        transcript_markdown: str | None = None,
        filename: str | None = None,
        project_id: str | None = None,
        workspace_id: str | None = None,
        project_title: str | None = None,
        client_id: str | None = None,
        model_config_id: str | None = None,
        start_analysis: bool = False,
        auto_advance: bool = False,
    ) -> MomIngestResult:
        if transcript_json is None and not (transcript_markdown and transcript_markdown.strip()):
            raise ValidationError("Provide either transcript_json or transcript_markdown")
        if transcript_json is not None and transcript_markdown and transcript_markdown.strip():
            raise ValidationError("Provide only one of transcript_json or transcript_markdown")

        if transcript_json is not None:
            raw_bytes = json.dumps(transcript_json, ensure_ascii=False, indent=2).encode("utf-8")
            resolved_filename = (filename or "mom_transcript.json").strip() or "mom_transcript.json"
            if not resolved_filename.lower().endswith(".json"):
                resolved_filename = f"{resolved_filename}.json"
            parse_mom_json(raw_bytes)
        else:
            raw_bytes = (transcript_markdown or "").encode("utf-8")
            resolved_filename = (filename or "mom_transcript.md").strip() or "mom_transcript.md"
            if not resolved_filename.lower().endswith((".md", ".markdown")):
                resolved_filename = f"{resolved_filename}.md"
            parse_markdown(raw_bytes)

        created_project_id: str | None = None
        workspace: Workspace | None = None
        if project_id:
            project = self._projects.get(project_id)
            if project is None:
                raise NotFoundError(f"Project not found: {project_id}")
            if workspace_id is not None and project.workspace_id != workspace_id:
                raise ValidationError("Project does not belong to the target workspace")
            if client_id is not None and project.client_id != client_id:
                raise ValidationError("Project does not belong to the target client")
            if project.workspace_id is not None:
                workspace = self._workspaces.get(project.workspace_id)
                if workspace is None:
                    raise NotFoundError(f"Workspace not found: {project.workspace_id}")
        else:
            resolved_client_id = client_id or None
            resolved_workspace_id = workspace_id
            if resolved_client_id is not None:
                if self._clients is None:
                    raise ValidationError("Client repository is unavailable for client validation")
                client = self._clients.get(resolved_client_id)
                if client is None:
                    raise NotFoundError(f"Client not found: {resolved_client_id}")
                if resolved_workspace_id is not None:
                    if client.workspace_id != resolved_workspace_id:
                        raise ValidationError("Client does not belong to the target workspace")
                elif client.workspace_id is not None:
                    resolved_workspace_id = client.workspace_id
                else:
                    # Standalone client (no workspace)
                    resolved_workspace_id = None
                    workspace = None

            if resolved_client_id is None or resolved_workspace_id is not None:
                workspace = self._resolve_workspace(resolved_workspace_id)

            derived_title = (project_title or "").strip()
            if not derived_title and transcript_json is not None:
                raw_title = transcript_json.get("title") or transcript_json.get("meeting_title")
                if raw_title:
                    derived_title = str(raw_title).strip()[:160]
            if not derived_title and transcript_markdown:
                first_line = transcript_markdown.strip().splitlines()[0].lstrip("# ").strip()
                derived_title = first_line[:160]
            if not derived_title:
                derived_title = "MOM Transcript Analysis"

            ts = utc_now_iso()
            project = self._projects.create(
                Project(
                    id=new_id(),
                    workspace_id=workspace.id if workspace is not None else None,
                    client_id=resolved_client_id,
                    name=derived_title,
                    created_at=ts,
                    updated_at=ts,
                )
            )
            created_project_id = project.id

        deduplicated = False
        created_source_id: str | None = None
        try:
            try:
                source, _ = self._sources.ingest_file(
                    project_id=project.id,
                    filename=resolved_filename,
                    raw=raw_bytes,
                )
                created_source_id = source.id
            except ConflictError:
                deduplicated = True
                content_hash = sha256_bytes(raw_bytes)
                matched = next(
                    (
                        s
                        for s in self._sources.list_by_project(project.id)
                        if s.content_hash == content_hash
                    ),
                    None,
                )
                if matched is None:
                    raise
                source = matched

            run: AnalysisRun | None = None
            if start_analysis:
                run = self._analyses.start_run(
                    project_id=project.id,
                    model_config_id=model_config_id or None,
                    auto_advance=auto_advance,
                )
        except Exception:
            if created_source_id is not None:
                self._sources.delete(created_source_id)
            if created_project_id is not None:
                self._projects.delete(created_project_id)
            raise

        return MomIngestResult(
            workspace=workspace,
            project=project,
            source=source,
            deduplicated=deduplicated,
            run=run,
        )
