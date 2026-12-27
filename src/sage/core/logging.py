"""Structured JSON logging via structlog with sensitive-field redaction."""

from __future__ import annotations

import logging
import sys
from collections.abc import MutableMapping
from typing import Any, cast

import structlog

_REDACTED_KEYS = frozenset(
    {
        "password",
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
        "credential",
        "credentials",
    }
)


def _redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        return _redact_mapping(cast(dict[str, Any], value))
    if isinstance(value, list):
        return [_redact_value(item) for item in cast(list[object], value)]
    return value


def _redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for key, value in data.items():
        if key.lower() in _REDACTED_KEYS:
            sanitized[key] = "***REDACTED***"
        else:
            sanitized[key] = _redact_value(value)
    return sanitized


def _redact_event_dict(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """Redact sensitive keys and normalize stdlib extra_data into data."""
    extra = event_dict.pop("extra_data", None)
    if isinstance(extra, dict):
        event_dict["data"] = _redact_mapping(cast(dict[str, Any], extra))
    extra_kw = event_dict.get("extra")
    if isinstance(extra_kw, dict) and "extra_data" in extra_kw:
        extra_kw_dict = cast(dict[str, Any], extra_kw)
        nested_extra = extra_kw_dict.pop("extra_data")
        if isinstance(nested_extra, dict) and "data" not in event_dict:
            event_dict["data"] = _redact_mapping(cast(dict[str, Any], nested_extra))
        if not extra_kw_dict:
            event_dict.pop("extra", None)
    for key in list(event_dict.keys()):
        if key.lower() in _REDACTED_KEYS:
            event_dict[key] = "***REDACTED***"
        elif isinstance(event_dict[key], (dict, list)):
            event_dict[key] = _redact_value(event_dict[key])
    return event_dict


def _extract_stdlib_extra(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """Lift extra_data attached to stdlib LogRecord into the event dict."""
    record = event_dict.get("_record")
    if record is not None:
        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict) and "extra_data" not in event_dict:
            event_dict["extra_data"] = extra
    return event_dict


def _shared_processors() -> list[structlog.types.Processor]:
    return [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
        _extract_stdlib_extra,
        _redact_event_dict,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]


class StructuredFormatter(structlog.stdlib.ProcessorFormatter):
    """Formats stdlib and structlog records as single-line structured JSON."""

    def __init__(self) -> None:
        super().__init__(
            foreign_pre_chain=_shared_processors(),
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.JSONRenderer(),
            ],
        )


def configure_logging(level: str = "INFO", env: str = "development") -> None:
    """Configure structlog and stdlib logging; enforce ERROR-only in production."""
    is_prod = env.strip().lower() in {"production", "prod"}
    effective_level = logging.ERROR if is_prod else getattr(logging, level.upper(), logging.INFO)

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *_shared_processors(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )

    formatter = StructuredFormatter()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger("sage")
    root.setLevel(effective_level)
    root.handlers.clear()
    root.addHandler(handler)
    root.propagate = False

    if is_prod:
        for third_party in ("uvicorn", "uvicorn.error", "uvicorn.access", "httpx"):
            logging.getLogger(third_party).setLevel(logging.ERROR)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a namespaced SAGE structlog logger."""
    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(f"sage.{name}"))
