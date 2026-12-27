"""Persistent filesystem storage for uploaded sources and exported artifacts."""

from __future__ import annotations

import contextlib
import re
from pathlib import Path

from sage.core.exceptions import NotFoundError, ValidationError

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _sanitize_filename(filename: str) -> str:
    base = Path(filename).name.strip()
    if not base:
        return "unnamed"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base)
    return cleaned[:180] or "unnamed"


def _validate_id_segment(value: str, label: str) -> str:
    if not value or not _SAFE_SEGMENT_RE.match(value):
        raise ValidationError(f"Invalid {label} path segment: {value!r}")
    return value


class FileStore:
    """Manages raw source files and exported artifacts on persistent disk."""

    def __init__(self, files_dir: Path, artifacts_dir: Path) -> None:
        self._files_dir = files_dir.resolve()
        self._artifacts_dir = artifacts_dir.resolve()
        self._files_dir.mkdir(parents=True, exist_ok=True)
        self._artifacts_dir.mkdir(parents=True, exist_ok=True)

    def _ensure_within(self, root: Path, target: Path) -> Path:
        resolved = target.resolve()
        if not resolved.is_relative_to(root):
            raise ValidationError("Resolved path escapes storage root")
        return resolved

    def save_source_bytes(self, project_id: str, source_id: str, filename: str, data: bytes) -> str:
        """Persist raw source bytes and return the relative path from files_dir."""
        pid = _validate_id_segment(project_id, "project_id")
        sid = _validate_id_segment(source_id, "source_id")
        safe_name = _sanitize_filename(filename)

        target = self._ensure_within(self._files_dir, self._files_dir / pid / sid / safe_name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return str(target.relative_to(self._files_dir))

    def read_source_bytes(self, relative_path: str) -> bytes:
        """Read raw bytes for a persisted source file."""
        target = self._ensure_within(self._files_dir, self._files_dir / relative_path)
        if not target.is_file():
            raise NotFoundError(f"Source file not found: {relative_path}")
        return target.read_bytes()

    def delete_source_file(self, relative_path: str) -> None:
        """Delete a persisted source file and clean up its empty parent directory."""
        target = self._ensure_within(self._files_dir, self._files_dir / relative_path)
        if target.is_file():
            target.unlink()
        if target.parent != self._files_dir and target.parent.is_dir():
            with contextlib.suppress(OSError):
                target.parent.rmdir()

    def save_artifact_export(self, project_id: str, filename: str, content: str | bytes) -> str:
        """Persist an exported artifact file and return its relative path."""
        pid = _validate_id_segment(project_id, "project_id")
        safe_name = _sanitize_filename(filename)
        target = self._ensure_within(self._artifacts_dir, self._artifacts_dir / pid / safe_name)
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
        return str(target.relative_to(self._artifacts_dir))

    def read_artifact_export(self, relative_path: str) -> bytes:
        """Read an exported artifact file."""
        target = self._ensure_within(self._artifacts_dir, self._artifacts_dir / relative_path)
        if not target.is_file():
            raise NotFoundError(f"Artifact export not found: {relative_path}")
        return target.read_bytes()
