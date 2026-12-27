"""Domain and application exception hierarchy."""

from __future__ import annotations


class SageError(Exception):
    """Base exception for all SAGE domain and application errors."""


class NotFoundError(SageError):
    """Raised when a requested entity does not exist."""


class ConflictError(SageError):
    """Raised on uniqueness or state-transition conflicts."""


class ValidationError(SageError):
    """Raised when input or domain invariants are violated."""


class StorageError(SageError):
    """Raised on database or filesystem persistence failures."""


class ProviderError(StorageError):
    """Raised on AI inference provider failures with retryability metadata."""

    def __init__(
        self,
        message: str,
        *,
        error_kind: str = "response_error",
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.error_kind = error_kind
        self.retryable = retryable
