"""Export service rendering SAGE artifacts and projects to JSON and Markdown."""

from __future__ import annotations

from typing import Any, Literal, cast

from sage.core.exceptions import NotFoundError
from sage.domain.entities import AgentArtifact, Project
from sage.domain.enums import ArtifactType
from sage.storage.repositories import (
    AgentArtifactRepository,
    AgentExecutionRepository,
    AnalysisRunRepository,
    ProjectRepository,
)

ExportFormat = Literal["json", "markdown"]


def _as_list(value: object) -> list[object]:
    return cast(list[object], value) if isinstance(value, list) else []


def _as_dict(value: Any) -> dict[str, Any]:
    return cast(dict[str, Any], value) if isinstance(value, dict) else {}


def _render_bullets(lines: list[str], title: str, items: list[object]) -> None:
    if not items:
        return
    lines.append(f"### {title}")
    for item in items:
        if isinstance(item, dict):
            item_d = cast(dict[str, Any], item)
            label = (
                item_d.get("name_or_role")
                or item_d.get("name")
                or item_d.get("title")
                or item_d.get("id")
                or ""
            )
            desc = (
                item_d.get("description")
                or item_d.get("objective")
                or item_d.get("summary")
                or item_d.get("rationale")
                or item_d.get("impact")
                or item_d.get("mitigation")
                or ""
            )
            if label and desc:
                lines.append(f"- **{label}**: {desc}")
            elif label:
                lines.append(f"- **{label}**")
            else:
                lines.append(f"- {item_d}")

            for field_key, field_label in (
                ("category", "Category"),
                ("phase_id", "Phase"),
                ("estimate", "Estimate"),
                ("estimate_confidence", "Confidence"),
                ("estimated_cost_tier", "Cost Tier"),
                ("complexity", "Complexity"),
                ("maintainability", "Maintainability"),
                ("influence", "Influence"),
            ):
                val = item_d.get(field_key)
                if val:
                    lines.append(f"  - {field_label}: {val}")

            for list_key, list_label in (
                ("deliverables", "Deliverables"),
                ("dependencies", "Dependencies"),
                ("acceptance_criteria", "Acceptance Criteria"),
                ("pros", "Pros"),
                ("cons", "Cons"),
                ("interests", "Interests"),
            ):
                vals = _as_list(item_d.get(list_key))
                if vals:
                    lines.append(f"  - {list_label}: {', '.join(str(v) for v in vals)}")
        else:
            lines.append(f"- {item}")
    lines.append("")


def render_artifact_markdown(artifact: AgentArtifact) -> str:
    """Render a structured SAGE artifact into readable Markdown."""
    c = artifact.content
    lines: list[str] = []

    if artifact.artifact_type == ArtifactType.PROBLEM_BRIEF:
        lines.append(f"## Problem Brief (v{artifact.version} · {artifact.status.value})")
        lines.append("")
        if c.get("executive_summary"):
            lines.extend(["### Executive Summary", str(c["executive_summary"]), ""])
        if c.get("current_situation"):
            lines.extend(["### Current Situation", str(c["current_situation"]), ""])
        _render_bullets(lines, "Business Objectives", _as_list(c.get("business_objectives")))
        _render_bullets(lines, "Stakeholders", _as_list(c.get("stakeholders")))
        _render_bullets(lines, "Identified Problems", _as_list(c.get("identified_problems")))
        _render_bullets(
            lines, "Functional Requirements", _as_list(c.get("functional_requirements"))
        )
        _render_bullets(
            lines, "Non-Functional Requirements", _as_list(c.get("non_functional_requirements"))
        )
        _render_bullets(lines, "Constraints", _as_list(c.get("constraints")))
        _render_bullets(lines, "Assumptions", _as_list(c.get("assumptions")))
        _render_bullets(lines, "Open Questions", _as_list(c.get("open_questions")))

    elif artifact.artifact_type == ArtifactType.SOLUTION_DESIGN:
        lines.append(f"## Solution Design (v{artifact.version} · {artifact.status.value})")
        lines.append("")
        rec = _as_dict(c.get("recommended_approach"))
        if rec:
            lines.append("### Recommended Approach")
            if rec.get("name"):
                lines.append(f"**{rec['name']}** ({rec.get('category', 'solution')})")
            if rec.get("summary"):
                lines.append(str(rec["summary"]))
            lines.append("")
        if c.get("justification"):
            lines.extend(["### Justification", str(c["justification"]), ""])
        if c.get("estimated_complexity"):
            lines.extend(["### Estimated Complexity", str(c["estimated_complexity"]), ""])
        _render_bullets(lines, "Alternative Approaches", _as_list(c.get("alternative_approaches")))
        _render_bullets(lines, "Comparison Criteria", _as_list(c.get("comparison_criteria")))
        _render_bullets(lines, "Trade-Offs", _as_list(c.get("trade_offs")))
        _render_bullets(
            lines, "Technology Recommendations", _as_list(c.get("technology_recommendations"))
        )
        _render_bullets(lines, "Risks", _as_list(c.get("risks")))

    elif artifact.artifact_type == ArtifactType.IMPLEMENTATION_PLAN:
        lines.append(f"## Implementation Plan (v{artifact.version} · {artifact.status.value})")
        lines.append("")
        _render_bullets(lines, "Objectives", _as_list(c.get("objectives")))
        _render_bullets(lines, "Prerequisites", _as_list(c.get("prerequisites")))
        _render_bullets(lines, "Phases", _as_list(c.get("phases")))
        _render_bullets(lines, "Tasks", _as_list(c.get("tasks")))
        _render_bullets(lines, "Dependencies", _as_list(c.get("dependencies")))
        _render_bullets(lines, "Deliverables", _as_list(c.get("deliverables")))
        _render_bullets(lines, "Acceptance Criteria", _as_list(c.get("acceptance_criteria")))
        _render_bullets(lines, "Risks", _as_list(c.get("risks")))
        est = c.get("estimates_and_confidence") or c.get("estimates")
        if est:
            lines.extend(["### Estimates & Confidence", str(est), ""])

    refs = _as_list(c.get("source_references"))
    if refs:
        lines.append("### Source References")
        for ref in refs:
            if isinstance(ref, dict):
                ref_d = cast(dict[str, Any], ref)
                lines.append(
                    f"- `{ref_d.get('source_id', '')}` / `{ref_d.get('chunk_id', '')}`: "
                    f"{ref_d.get('excerpt', '')}"
                )
        lines.append("")

    return "\n".join(lines).strip() + "\n"


class ExportService:
    def __init__(
        self,
        projects: ProjectRepository,
        runs: AnalysisRunRepository,
        executions: AgentExecutionRepository,
        artifacts: AgentArtifactRepository,
    ) -> None:
        self._projects = projects
        self._runs = runs
        self._executions = executions
        self._artifacts = artifacts

    def export_artifact_json(self, artifact_id: str) -> dict[str, Any]:
        artifact = self._artifacts.get(artifact_id)
        if artifact is None:
            raise NotFoundError(f"AgentArtifact not found: {artifact_id}")
        return artifact.model_dump(mode="json")

    def export_artifact_markdown(self, artifact_id: str) -> str:
        artifact = self._artifacts.get(artifact_id)
        if artifact is None:
            raise NotFoundError(f"AgentArtifact not found: {artifact_id}")
        return render_artifact_markdown(artifact)

    def _latest_project_artifacts(self, project: Project) -> list[AgentArtifact]:
        all_artifacts = self._artifacts.list_by_project(project.id)

        latest_by_type: dict[ArtifactType, AgentArtifact] = {}
        for art in sorted(all_artifacts, key=lambda a: (a.created_at, a.version)):
            latest_by_type[art.artifact_type] = art

        ordered: list[AgentArtifact] = []
        for atype in (
            ArtifactType.PROBLEM_BRIEF,
            ArtifactType.SOLUTION_DESIGN,
            ArtifactType.IMPLEMENTATION_PLAN,
        ):
            if atype in latest_by_type:
                ordered.append(latest_by_type[atype])
        return ordered

    def export_project_json(self, project_id: str) -> dict[str, Any]:
        project = self._projects.get(project_id)
        if project is None:
            raise NotFoundError(f"Project not found: {project_id}")
        artifacts = self._latest_project_artifacts(project)
        return {
            "project": project.model_dump(mode="json"),
            "artifacts": [a.model_dump(mode="json") for a in artifacts],
        }

    def export_project_markdown(self, project_id: str) -> str:
        project = self._projects.get(project_id)
        if project is None:
            raise NotFoundError(f"Project not found: {project_id}")
        artifacts = self._latest_project_artifacts(project)
        lines: list[str] = [f"# {project.name}", ""]
        if project.description:
            lines.extend([project.description, ""])
        if not artifacts:
            lines.append("_No artifacts generated yet._\n")
            return "\n".join(lines)
        for art in artifacts:
            lines.append(render_artifact_markdown(art))
        return "\n".join(lines).strip() + "\n"
