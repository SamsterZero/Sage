"""Application configuration using Pydantic Settings."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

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
    allow_unauthenticated_remote: bool = False
    allowed_model_hosts: str = "localhost,127.0.0.1,::1,ollama"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    host: str = "127.0.0.1"
    port: int = 8000

    def is_loopback_host(self) -> bool:
        return self.host.strip().lower() in {"127.0.0.1", "localhost", "::1"}

    def is_production(self) -> bool:
        return self.env.strip().lower() in {"production", "prod"}

    def resolved_log_level(self) -> str:
        """Return ERROR in production so only error logs are emitted."""
        if self.is_production():
            return "ERROR"
        return self.log_level

    def resolved_allowed_model_hosts(self) -> set[str]:
        hosts = {h.strip().lower() for h in self.allowed_model_hosts.split(",") if h.strip()}
        ollama_host = urlsplit(self.ollama_endpoint).hostname
        if ollama_host:
            hosts.add(ollama_host.lower())
        return hosts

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
