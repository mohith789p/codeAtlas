"""RAG & Hybrid Retrieval Audit Manager."""

import json
import logging
from typing import List, Optional

from app.integrations.postgres.client import postgres_client
from app.models.retrieval import Citation, SearchResult

logger = logging.getLogger(__name__)


def record_rag_run(
    *,
    request_id: str,
    repo_id: str,
    query: str,
    mode: str,
    limit_requested: int,
    model: str,
    status: str,
    is_stream: bool = False,
    file_path_filter: Optional[str] = None,
    language_filter: Optional[str] = None,
    answer: Optional[str] = None,
    citations: Optional[List[Citation]] = None,
    sources: Optional[List[SearchResult]] = None,
    error_code: Optional[str] = None,
    error_message: Optional[str] = None,
    duration_ms: Optional[float] = None,
) -> None:
    """
    Persists a RAG query run and its retrieved chunk scores in one transaction.
    Fail-safe: logs and returns if DB is unconfigured or errors.
    """
    if not postgres_client.is_ready:
        return

    citations_json = json.dumps([c.model_dump() for c in (citations or [])])

    try:
        with postgres_client.connection() as conn:
            if conn is None:
                return
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO rag_runs (
                        request_id, repo_id, query, mode, limit_requested,
                        file_path_filter, language_filter, is_stream, model,
                        status, answer, citations, error_code, error_message, duration_ms
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        request_id,
                        repo_id,
                        query,
                        mode,
                        limit_requested,
                        file_path_filter,
                        language_filter,
                        is_stream,
                        model,
                        status,
                        answer,
                        citations_json,
                        error_code,
                        error_message,
                        duration_ms,
                    ),
                )
                row = cur.fetchone()
                rag_run_id = row[0] if row else None

                if rag_run_id is not None and sources:
                    chunk_rows = [
                        (
                            rag_run_id,
                            src.chunk_id,
                            rank,
                            float(src.score),
                            float(src.vector_score) if src.vector_score is not None else None,
                            float(src.keyword_score) if src.keyword_score is not None else None,
                            float(src.rrf_score) if src.rrf_score is not None else None,
                            src.search_type,
                            src.metadata.file_path,
                            src.metadata.start_line,
                            src.metadata.end_line,
                            json.dumps(src.metadata.model_dump()),
                        )
                        for rank, src in enumerate(sources, start=1)
                    ]
                    cur.executemany(
                        """
                        INSERT INTO rag_retrieved_chunks (
                            rag_run_id, chunk_id, rank, score,
                            vector_score, keyword_score, rrf_score,
                            search_type, file_path, start_line, end_line, metadata
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                        """,
                        chunk_rows,
                    )
            conn.commit()
            logger.info(
                "RAG audit recorded",
                extra={
                    "stage": "db_rag_audit",
                    "rag_run_id": rag_run_id,
                    "repo_id": repo_id,
                    "status": status,
                    "is_stream": is_stream,
                    "source_count": len(sources or []),
                    "citation_count": len(citations or []),
                },
            )
    except Exception:
        logger.exception("Failed to record RAG audit run in PostgreSQL", extra={"stage": "db_rag_audit", "repo_id": repo_id})
