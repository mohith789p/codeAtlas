"""
Structured JSON Logging & Request Correlation
=============================================
Decoupled observability utilities using Python's standard logging and contextvars.
Any module can use standard `logging.getLogger(__name__)` without importing
FastAPI or middleware internals.
"""

from contextvars import ContextVar, Token
from datetime import datetime, timezone
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
from typing import Any, Dict, Optional, Union

_request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)

_STANDARD_RECORD_ATTRS = frozenset({
    "name", "msg", "args", "levelname", "levelno", "pathname", "filename",
    "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName",
    "created", "msecs", "relativeCreated", "thread", "threadName",
    "processName", "process", "message", "asctime", "request_id", "taskName",
})


def get_request_id() -> Optional[str]:
    """Returns the correlation/request ID for the current execution context."""
    return _request_id_var.get()


def set_request_id(request_id: str) -> Token[Optional[str]]:
    """Binds a correlation/request ID to the current execution context."""
    return _request_id_var.set(request_id)


def reset_request_id(token: Token[Optional[str]]) -> None:
    """Restores the previous correlation/request ID in the current context."""
    _request_id_var.reset(token)


class RequestIdFilter(logging.Filter):
    """Injects the active context's request_id into every LogRecord."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id() or "-"
        return True


class JsonFormatter(logging.Formatter):
    """Formats LogRecords as single-line JSON objects for structured log parsing."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }

        for key, value in record.__dict__.items():
            if key not in _STANDARD_RECORD_ATTRS and not key.startswith("_"):
                payload[key] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def configure_logging(
    level: str = "INFO",
    log_file: Optional[Union[str, Path]] = None,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
) -> None:
    """
    Configures root logging with JSON output and RequestIdFilter.
    Writes to stdout and, when log_file is provided, to a rotating log file.
    Safe to call multiple times; avoids duplicating handlers.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    formatter = JsonFormatter()
    request_filter = RequestIdFilter()

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(numeric_level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(request_filter)

    root_logger.handlers.clear()
    root_logger.addHandler(stream_handler)

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(request_filter)
        root_logger.addHandler(file_handler)
