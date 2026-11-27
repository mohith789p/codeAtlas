"""API tests: FastAPI route contracts, streaming, validation, and error mapping."""

from unittest.mock import patch
from fastapi.testclient import TestClient

from app.core.exceptions.repository import (
    InvalidRepositoryURLError,
    RateLimitExceededError,
    RepositoryNotFoundError,
)
from app.core.exceptions.retrieval import GenerationAPIError, RetrievalError, UnsupportedQueryTypeError
from app.main import app
from app.models.indexing import IndexingMetrics
from app.models.repository import ExtractionResult, RepositoryInfo, RepositoryMetadata, RepositoryResult
from app.models.retrieval import RAGResponse
from app.workflows.indexing import IndexingWorkflowResult

client = TestClient(app)


def test_post_index_success():
    mock_result = IndexingWorkflowResult(
        repository=RepositoryResult(
            info=RepositoryInfo(
                original_url="https://github.com/octocat/demo",
                normalized_url="https://github.com/octocat/demo",
                owner="octocat",
                repo="demo",
                full_name="octocat/demo",
            ),
            metadata=RepositoryMetadata(
                name="demo",
                full_name="octocat/demo",
                owner="octocat",
                web_url="https://github.com/octocat/demo",
                clone_url="https://github.com/octocat/demo.git",
            ),
            extraction=ExtractionResult(
                extract_path="storage/repos/octocat/demo",
                files_extracted=2,
                total_size_bytes=120,
                commit_ref="main",
            ),
        ),
        metrics=IndexingMetrics(repo_id="octocat/demo", files_scanned=2, files_indexed=2, total_chunks=3),
    )

    with patch("app.api.routes.indexing.run_indexing_workflow", return_value=mock_result):
        res = client.post("/api/index", json={"url": "https://github.com/octocat/demo"})

    assert res.status_code == 200
    assert res.json()["metrics"]["repo_id"] == "octocat/demo"


def test_post_index_error_mappings():
    for exc, expected_status in [
        (InvalidRepositoryURLError("bad url"), 400),
        (RepositoryNotFoundError("not found"), 404),
        (RateLimitExceededError("rate limited"), 429),
    ]:
        with patch("app.api.routes.indexing.run_indexing_workflow", side_effect=exc):
            res = client.post("/api/index", json={"url": "https://github.com/octocat/demo"})
        assert res.status_code == expected_status


def test_post_chat_and_stream():
    mock_rag = RAGResponse(answer="Hello [a.py:1-2]", repo_id="octocat/demo", query="hi")
    with patch("app.api.routes.chat.run_chat_workflow", return_value=mock_rag):
        res = client.post("/api/chat", json={"query": "hi", "repo_id": "octocat/demo"})
    assert res.status_code == 200
    assert res.json()["answer"] == "Hello [a.py:1-2]"

    with patch("app.api.routes.chat.stream_chat_workflow", return_value=iter(["Hello ", "world"])):
        stream_res = client.post("/api/chat/stream", json={"query": "hi", "repo_id": "octocat/demo"})
    assert stream_res.status_code == 200
    assert stream_res.text == "Hello world"


def test_post_chat_error_mappings_and_validation():
    with patch("app.api.routes.chat.run_chat_workflow", side_effect=UnsupportedQueryTypeError("bad mode")):
        assert client.post("/api/chat", json={"query": "hi", "repo_id": "octocat/demo"}).status_code == 400

    with patch("app.api.routes.chat.run_chat_workflow", side_effect=GenerationAPIError("llm down")):
        assert client.post("/api/chat", json={"query": "hi", "repo_id": "octocat/demo"}).status_code == 502

    assert client.post("/api/chat", json={"query": "", "repo_id": "octocat/demo"}).status_code == 422


def test_post_chat_stream_error_mappings_and_audit():
    with patch("app.api.routes.chat.stream_chat_workflow", side_effect=UnsupportedQueryTypeError("bad mode")):
        assert client.post("/api/chat/stream", json={"query": "hi", "repo_id": "octocat/demo"}).status_code == 400

    with patch("app.api.routes.chat.stream_chat_workflow", side_effect=RetrievalError("db down")):
        with patch("app.api.routes.chat.record_rag_run") as mock_record:
            assert client.post("/api/chat/stream", json={"query": "hi", "repo_id": "octocat/demo"}).status_code == 502
            assert mock_record.call_args.kwargs["status"] == "error"
            assert mock_record.call_args.kwargs["error_code"] == "RetrievalError"

    def failing_stream():
        raise GenerationAPIError("429 rate limit")
        yield ""  # pragma: no cover

    with patch("app.api.routes.chat.stream_chat_workflow", return_value=failing_stream()):
        with patch("app.api.routes.chat.record_rag_run") as mock_record:
            res = client.post("/api/chat/stream", json={"query": "hi", "repo_id": "octocat/demo"})
    assert res.status_code == 200
    assert "unable to generate an answer" in res.text.lower()
    assert mock_record.call_args.kwargs["status"] == "error"
    assert mock_record.call_args.kwargs["error_code"] == "GenerationAPIError"
    assert mock_record.call_args.kwargs["error_message"] == "429 rate limit"
