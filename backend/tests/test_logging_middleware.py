import json
import logging

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from app.api.middleware.request_id import RequestIdMiddleware
from app.core.logging import (
    JsonFormatter,
    RequestIdFilter,
    configure_logging,
    get_request_id,
    reset_request_id,
    set_request_id,
)


def test_json_formatter_includes_request_id_and_extra():
    formatter = JsonFormatter()
    log_filter = RequestIdFilter()
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Stage completed",
        args=(),
        exc_info=None,
    )
    record.stage = "retrieve"
    record.chunk_count = 4

    token = set_request_id("req-abc123")
    try:
        assert log_filter.filter(record) is True
        parsed = json.loads(formatter.format(record))
    finally:
        reset_request_id(token)

    assert parsed["request_id"] == "req-abc123"
    assert parsed["stage"] == "retrieve"
    assert parsed["chunk_count"] == 4
    assert parsed["message"] == "Stage completed"


def test_request_id_middleware_echoes_and_propagates_to_stream():
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)

    @app.get("/ping")
    def ping():
        return {"request_id": get_request_id()}

    @app.get("/stream")
    def stream():
        def gen():
            yield f"id:{get_request_id()}"

        return StreamingResponse(gen(), media_type="text/plain")

    client = TestClient(app)

    res_auto = client.get("/ping")
    assert res_auto.status_code == 200
    generated_id = res_auto.headers.get("x-request-id")
    assert generated_id
    assert res_auto.json()["request_id"] == generated_id

    res_custom = client.get("/stream", headers={"X-Request-ID": "custom-42"})
    assert res_custom.status_code == 200
    assert res_custom.headers.get("x-request-id") == "custom-42"
    assert res_custom.text == "id:custom-42"
    assert get_request_id() is None


def test_configure_logging_writes_to_rotating_file(tmp_path):
    log_path = tmp_path / "logs" / "app.log"
    configure_logging(level="INFO", log_file=log_path, max_bytes=1024, backup_count=2)

    test_logger = logging.getLogger("app.test_file")
    token = set_request_id("req-file-1")
    try:
        test_logger.info("Persisted log entry", extra={"stage": "verify"})
    finally:
        reset_request_id(token)

    for handler in logging.getLogger().handlers:
        handler.flush()
        handler.close()
    logging.getLogger().handlers.clear()

    content = log_path.read_text(encoding="utf-8").strip()
    parsed = json.loads(content)
    assert parsed["request_id"] == "req-file-1"
    assert parsed["stage"] == "verify"
    assert parsed["message"] == "Persisted log entry"
