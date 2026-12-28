"""ID generation, content hashing, and secret resolution."""

from __future__ import annotations

import hashlib
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

import keyring
from keyring.errors import KeyringError, NoKeyringError, PasswordDeleteError

from sage.core.exceptions import ValidationError

KEYRING_SERVICE_NAME = "sage-integrations"
_SAFE_SECRET_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def new_id() -> str:
    """Generate a new UUIDv4 string identifier."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC)


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return utc_now().isoformat()


def sha256_bytes(data: bytes) -> str:
    """Compute hex SHA-256 digest for raw bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    """Compute hex SHA-256 digest for UTF-8 text."""
    return sha256_bytes(text.encode("utf-8"))


class SecretResolver:
    """Resolves opaque secret_ref keys without storing secrets in the database.

    Resolution order:
    1. Container secret file at ``<secrets_dir>/<secret_ref>`` (when safe filename)
    2. Environment variable matching ``secret_ref`` or ``SAGE_SECRET_<NORMALIZED>``
    3. OS keyring under service ``sage-integrations``
    """

    def __init__(self, secrets_dir: Path = Path("/run/secrets")) -> None:
        self._secrets_dir = secrets_dir

    def resolve(self, secret_ref: str | None) -> str | None:
        if not secret_ref:
            return None

        # 1. Container secret file (e.g., Podman/Docker /run/secrets/<name>)
        if _SAFE_SECRET_NAME_RE.match(secret_ref):
            secret_file = self._secrets_dir / secret_ref
            if secret_file.is_file():
                return secret_file.read_text(encoding="utf-8").strip()

        # 2. Environment variables
        if secret_ref in os.environ:
            return os.environ[secret_ref]
        normalized = "SAGE_SECRET_" + re.sub(r"[^A-Za-z0-9]+", "_", secret_ref).upper().strip("_")
        if normalized in os.environ:
            return os.environ[normalized]

        # 3. OS Keyring (local personal use)
        try:
            return keyring.get_password(KEYRING_SERVICE_NAME, secret_ref)
        except KeyringError:
            return None

    def set_local_secret(self, secret_ref: str, secret_value: str) -> None:
        """Store a secret in the local OS keyring."""
        try:
            keyring.set_password(KEYRING_SERVICE_NAME, secret_ref, secret_value)
        except NoKeyringError as exc:
            raise ValidationError(
                "Local OS keyring is unavailable in this environment; "
                "use secret_ref with SAGE_SECRET_<REF> in .env or /run/secrets/<ref> instead."
            ) from exc

    def delete_local_secret(self, secret_ref: str) -> None:
        """Remove a secret from the local OS keyring if present; raise on backend failure."""
        try:
            keyring.delete_password(KEYRING_SERVICE_NAME, secret_ref)
        except (PasswordDeleteError, NoKeyringError):
            # Already absent or no keyring daemon in container.
            return
