from contextlib import contextmanager
from unittest.mock import MagicMock

from app.db.relational_db import chunk_manager, rag_audit_manager, repo_manager
from app.integrations.postgres.client import PostgresClient
from app.models.indexing import CodeChunk, CodeMetadata, IndexingMetrics
from app.models.retrieval import Citation, SearchResult


def test_postgres_client_open_noop_when_unconfigured():
    client = PostgresClient()
    assert client.open("") is False
    assert client.is_ready is False


def test_replace_repo_chunks_persists_backup_embeddings(monkeypatch):
    mock_cursor = MagicMock()
    mock_conn = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

    @contextmanager
    def fake_conn():
        yield mock_conn

    monkeypatch.setattr(chunk_manager.postgres_client, "_pool", object())
    monkeypatch.setattr(chunk_manager.postgres_client, "connection", fake_conn)

    chunk = CodeChunk(
        chunk_id="chk-1",
        repo_id="owner/repo",
        code="def hi(): pass",
        context="",
        text="def hi(): pass",
        token_count=4,
        metadata=CodeMetadata(
            file_path="app/main.py",
            start_line=1,
            end_line=1,
            start_byte=0,
            end_byte=14,
            language="python",
        ),
    )
    chunk_manager.replace_repo_chunks(
        repo_id="owner/repo",
        chunks=[chunk],
        vectors=[[0.1, 0.2, 0.3]],
        embedding_model="models/gemini-embedding-2",
    )

    mock_cursor.execute.assert_called_once_with("DELETE FROM code_chunks WHERE repo_id = %s", ("owner/repo",))
    mock_cursor.executemany.assert_called_once()
    inserted_rows = mock_cursor.executemany.call_args[0][1]
    assert inserted_rows[0][0] == "chk-1"
    assert inserted_rows[0][13] == [0.1, 0.2, 0.3]
    assert inserted_rows[0][14] == "models/gemini-embedding-2"
    assert inserted_rows[0][15] == 3
    mock_conn.commit.assert_called_once()


def test_record_rag_run_persists_run_and_retrieved_scores(monkeypatch):
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = (99,)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

    @contextmanager
    def fake_conn():
        yield mock_conn

    monkeypatch.setattr(rag_audit_manager.postgres_client, "_pool", object())
    monkeypatch.setattr(rag_audit_manager.postgres_client, "connection", fake_conn)

    src = SearchResult(
        chunk_id="chk-1",
        repo_id="owner/repo",
        code="def hi(): pass",
        score=0.032,
        vector_score=0.85,
        keyword_score=1.42,
        rrf_score=0.032,
        search_type="hybrid",
        metadata=CodeMetadata(
            file_path="app/main.py",
            start_line=1,
            end_line=1,
            start_byte=0,
            end_byte=14,
            language="python",
        ),
    )
    citation = Citation(file_path="app/main.py", start_line=1, end_line=1, is_verified=True)

    rag_audit_manager.record_rag_run(
        request_id="req-xyz",
        repo_id="owner/repo",
        query="where is hi?",
        mode="hybrid",
        limit_requested=10,
        model="openai/gpt-oss-120b",
        status="success",
        answer="In app/main.py",
        citations=[citation],
        sources=[src],
        duration_ms=123.4,
    )

    mock_cursor.execute.assert_called_once()
    mock_cursor.executemany.assert_called_once()
    chunk_rows = mock_cursor.executemany.call_args[0][1]
    assert chunk_rows[0][0] == 99
    assert chunk_rows[0][1] == "chk-1"
    assert chunk_rows[0][2] == 1
    assert chunk_rows[0][3] == 0.032
    assert chunk_rows[0][4] == 0.85
    assert chunk_rows[0][5] == 1.42
    assert chunk_rows[0][6] == 0.032
    assert chunk_rows[0][7] == "hybrid"
    mock_conn.commit.assert_called_once()


def test_repo_manager_noop_when_unconfigured(monkeypatch):
    monkeypatch.setattr(repo_manager.postgres_client, "_pool", None)
    repo_manager.upsert_repository(repo_id="owner/repo", status="ready")
    repo_manager.record_indexing_run(IndexingMetrics(repo_id="owner/repo"))
