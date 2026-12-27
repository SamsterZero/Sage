"""Unit tests for core config, logging redaction, SecretResolver, FileStore, and contracts."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from sage.core.config import Settings
from sage.core.exceptions import NotFoundError, ValidationError
from sage.core.logging import StructuredFormatter, configure_logging, get_logger
from sage.core.security import SecretResolver, sha256_text
from sage.domain.contracts import (
    ImplementationPlan,
    ProblemBrief,
    SolutionCategory,
    SolutionDesign,
    SolutionOption,
    SourceReference,
)
from sage.storage.filestore import FileStore


def test_settings_directories(tmp_path: Path) -> None:
    cfg = Settings(data_dir=tmp_path / "sage_data")
    cfg.ensure_directories()
    assert cfg.resolved_db_path == tmp_path / "sage_data" / "sage.db"
    assert cfg.resolved_files_dir.is_dir()
    assert cfg.resolved_artifacts_dir.is_dir()


def test_structured_formatter_redacts_secrets() -> None:
    formatter = StructuredFormatter()
    record = logging.LogRecord(
        name="sage.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )
    record.extra_data = {"api_key": "super-secret", "nested": {"token": "abc"}, "safe": "ok"}
    parsed = json.loads(formatter.format(record))
    assert parsed["data"]["api_key"] == "***REDACTED***"
    assert parsed["data"]["nested"]["token"] == "***REDACTED***"
    assert parsed["data"]["safe"] == "ok"


def test_production_logging_only_emits_errors(capsys: pytest.CaptureFixture[str]) -> None:
    cfg = Settings(env="production", log_level="DEBUG")
    assert cfg.resolved_log_level() == "ERROR"

    configure_logging(cfg.resolved_log_level(), env=cfg.env)
    logger = get_logger("test_prod")
    logger.debug("debug hidden")
    logger.info("info hidden")
    logger.warning("warning hidden")
    logger.error("error visible", api_key="secret-value")
    logger.error(
        "extra shape visible",
        extra={"extra_data": {"token": "extra-secret", "safe": "yes"}},
    )

    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 2
    payload = json.loads(out[0])
    assert payload["event"] == "error visible"
    assert payload["level"] == "error"
    assert payload["api_key"] == "***REDACTED***"

    extra_payload = json.loads(out[1])
    assert extra_payload["data"]["token"] == "***REDACTED***"
    assert extra_payload["data"]["safe"] == "yes"

    # Restore default logging level for subsequent tests
    configure_logging("INFO", env="development")


def test_secret_resolver_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secrets_dir = tmp_path / "secrets"
    secrets_dir.mkdir()
    (secrets_dir / "webhook_token").write_text("from-container-secret\n", encoding="utf-8")

    resolver = SecretResolver(secrets_dir=secrets_dir)
    assert resolver.resolve("webhook_token") == "from-container-secret"

    monkeypatch.setenv("SAGE_SECRET_API_TOKEN", "from-env")
    assert resolver.resolve("api/token") == "from-env"

    # Traversal ref must not read outside secrets_dir
    assert resolver.resolve("../etc/passwd") is None
    assert resolver.resolve(None) is None


def test_filestore_save_read_delete_and_traversal(tmp_path: Path) -> None:
    store = FileStore(tmp_path / "files", tmp_path / "artifacts")
    rel = store.save_source_bytes("proj-1", "src-1", "meeting notes.md", b"# Hello")
    assert store.read_source_bytes(rel) == b"# Hello"

    export_rel = store.save_artifact_export("proj-1", "plan.md", "# Plan")
    assert store.read_artifact_export(export_rel) == b"# Plan"

    store.delete_source_file(rel)
    with pytest.raises(NotFoundError):
        store.read_source_bytes(rel)

    with pytest.raises(ValidationError):
        store.save_source_bytes("../escape", "src-1", "a.txt", b"x")
    with pytest.raises(ValidationError):
        store.read_source_bytes("../../etc/passwd")


def test_agent_output_contracts() -> None:
    ref = SourceReference(source_id="src-1", chunk_id=1, source_name="notes.md")
    brief = ProblemBrief(
        executive_summary="Reduce manual invoice work",
        current_situation="Manual spreadsheets",
        source_references=[ref],
    )
    assert brief.schema_version == "1.0"

    design = SolutionDesign(
        recommended_approach=SolutionOption(
            id="opt-1",
            name="Use existing SaaS billing automation",
            category=SolutionCategory.SAAS_PRODUCT,
            summary="Adopt off-the-shelf tool",
        ),
        justification="Cheapest and fastest",
        source_references=[ref],
    )
    assert design.recommended_approach.category == SolutionCategory.SAAS_PRODUCT

    plan = ImplementationPlan(
        objectives=["Automate reconciliation"],
        estimates_and_confidence="2-3 weeks (medium confidence)",
        source_references=[ref],
    )
    assert sha256_text(plan.model_dump_json())
