"""Shared prompt assembly and source-traceability formatting for SAGE agents."""

from __future__ import annotations

import json
from functools import lru_cache

from pydantic import BaseModel

from sage.agents.base import AgentContext

ANTI_HALLUCINATION_RULES = (
    "QUALITY & GROUNDING RULES:\n"
    "1. Never silently invent missing requirements or present assumptions as confirmed facts.\n"
    "2. Distinguish confirmed facts (cited in source_references) from assumptions and "
    "open_questions.\n"
    "3. Every SourceReference must use the exact source_id, chunk_id (integer), source_name, and "
    "a short verbatim excerpt from the provided source chunks.\n"
    "4. Be specific, concrete, and testable—avoid vague filler like 'improve system' or 'TBD'.\n"
    "5. Return ONLY a single valid JSON object matching the provided JSON schema."
)


@lru_cache(maxsize=16)
def _compact_schema_json(output_model: type[BaseModel]) -> str:
    return json.dumps(output_model.model_json_schema(), separators=(",", ":"))


def format_context_prompt(context: AgentContext, output_model: type[BaseModel]) -> str:
    """Render project context, source chunks, prior artifacts, and human feedback."""
    sections: list[str] = [
        f"# Project\nName: {context.project.name}\n"
        f"Description: {context.project.description or '(none)'}"
    ]

    if context.sources:
        source_lines = [
            f"- id={s.id} | name={s.name} | type={s.source_type.value}" for s in context.sources
        ]
        sections.append("# Ingested Sources\n" + "\n".join(source_lines))

    if context.chunks:
        source_name_by_id = {s.id: s.name for s in context.sources}
        chunk_blocks: list[str] = []
        for chunk in context.chunks:
            sname = source_name_by_id.get(chunk.source_id, "unknown")
            loc = json.dumps(chunk.location, separators=(",", ":"), ensure_ascii=False)
            header = (
                f"[source_id={chunk.source_id} chunk_id={chunk.id} "
                f"source_name={sname} location={loc}]"
            )
            chunk_blocks.append(f"{header}\n{chunk.content}")
        sections.append("# Source Chunks\n" + "\n\n".join(chunk_blocks))
    else:
        sections.append("# Source Chunks\n(No source chunks available.)")

    if context.input_artifacts:
        artifact_blocks = [
            f"## {art.artifact_type.value} (v{art.version}, id={art.id})\n"
            + json.dumps(art.content, separators=(",", ":"), ensure_ascii=False)
            for art in context.input_artifacts
        ]
        sections.append("# Approved Prior Artifacts\n" + "\n\n".join(artifact_blocks))

    if context.clarification_answers:
        qa_lines = [f"- {q}: {a}" for q, a in context.clarification_answers.items()]
        sections.append("# Clarification Answers from User\n" + "\n".join(qa_lines))

    if context.reviewer_notes:
        sections.append(f"# Reviewer Notes\n{context.reviewer_notes}")

    sections.append(f"# Required Output JSON Schema\n{_compact_schema_json(output_model)}")

    return "\n\n".join(sections)
