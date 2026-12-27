"""Application configuration using Pydantic Settings."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_prefix="SAGE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    log_level: str = "INFO"

    data_dir: Path = Path("./data")
    db_path: Path | None = None
    files_dir: Path | None = None
    artifacts_dir: Path | None = None

    ollama_endpoint: str = "http://localhost:11434"
    default_model: str = "qwen3:4b"
    default_context_window: int = Field(default=8192, gt=0)

    api_key: str | None = None
    host: str = "127.0.0.1"
    port: int = 8000

    @property
    def resolved_db_path(self) -> Path:
        return self.db_path or (self.data_dir / "sage.db")

    @property
    def resolved_files_dir(self) -> Path:
        return self.files_dir or (self.data_dir / "files")

    @property
    def resolved_artifacts_dir(self) -> Path:
        return self.artifacts_dir or (self.data_dir / "artifacts")

    def ensure_directories(self) -> None:
        """Create persistent storage directories if they do not exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.resolved_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.resolved_files_dir.mkdir(parents=True, exist_ok=True)
        self.resolved_artifacts_dir.mkdir(parents=True, exist_ok=True)
