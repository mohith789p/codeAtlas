"""
Request ID ASGI Middleware
==========================
Assigns a correlation ID to every HTTP request (preserving incoming X-Request-ID
when provided), echoes it on the response, and logs request lifecycle timing.
Uses raw ASGI so streaming responses retain the request_id until completion.
"""

import logging
import time
import uuid
from typing import Callable, Iterable, Tuple

from app.core.logging import reset_request_id, set_request_id

logger = logging.getLogger(__name__)

_HEADER_NAME = b"x-request-id"


def _extract_header(headers: Iterable[Tuple[bytes, bytes]], name: bytes) -> str | None:
    for key, value in headers:
        if key.lower() == name:
            decoded = value.decode("latin-1").strip()
            if decoded:
                return decoded
    return None


class RequestIdMiddleware:
    """Pure ASGI middleware that manages per-request correlation IDs."""

    def __init__(self, app: Callable) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_id = _extract_header(scope.get("headers", ()), _HEADER_NAME) or uuid.uuid4().hex[:12]
        method = scope.get("method", "")
        path = scope.get("path", "")
        status_code = 500
        start = time.perf_counter()

        token = set_request_id(request_id)
        logger.info("HTTP request started", extra={"stage": "http_in", "method": method, "path": path})

        async def send_with_request_id(message: dict) -> None:
            nonlocal status_code
            if message.get("type") == "http.response.start":
                status_code = message.get("status", 500)
                headers = list(message.get("headers", []))
                if not any(k.lower() == _HEADER_NAME for k, _ in headers):
                    headers.append((_HEADER_NAME, request_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                "HTTP request completed",
                extra={
                    "stage": "http_out",
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
            reset_request_id(token)
