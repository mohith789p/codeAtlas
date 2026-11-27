"""Repository & Indexing Run Manager."""

import logging
from typing import Optional

from app.core.logging import get_request_id
from app.integrations.postgres.client import postgres_client
from app.models.indexing import IndexingMetrics

logger = logging.getLogger(__name__)


def upsert_repository(
    repo_id: str,
    repo_url: Optional[str] = None,
    default_branch: Optional[str] = None,
    local_path: Optional[str] = None,
    status: str = "ready",
    total_files: int = 0,
    total_chunks: int = 0,
    total_tokens: int = 0,
) -> None:
    """Inserts or updates repository metadata in PostgreSQL (fail-safe)."""
    if not postgres_client.is_ready:
        return

    try:
        with postgres_client.connection() as conn:
            if conn is None:
                return
            conn.execute(
                """
                INSERT INTO repositories (
                    repo_id, repo_url, default_branch, local_path, status,
                    total_files, total_chunks, total_tokens, last_indexed_at, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                ON CONFLICT (repo_id) DO UPDATE SET
                    repo_url = COALESCE(EXCLUDED.repo_url, repositories.repo_url),
                    default_branch = COALESCE(EXCLUDED.default_branch, repositories.default_branch),
                    local_path = COALESCE(EXCLUDED.local_path, repositories.local_path),
                    status = EXCLUDED.status,
                    total_files = EXCLUDED.total_files,
                    total_chunks = EXCLUDED.total_chunks,
                    total_tokens = EXCLUDED.total_tokens,
                    last_indexed_at = CASE
                        WHEN EXCLUDED.status = 'ready' THEN NOW()
                        ELSE repositories.last_indexed_at
                    END,
                    updated_at = NOW()
                """,
                (
                    repo_id,
                    repo_url,
                    default_branch,
                    local_path,
                    status,
                    total_files,
                    total_chunks,
                    total_tokens,
                ),
            )
            conn.commit()
            logger.info(
                "Repository metadata upserted",
                extra={"stage": "db_repo", "repo_id": repo_id, "status": status, "total_chunks": total_chunks},
            )
    except Exception:
        logger.exception("Failed to upsert repository in PostgreSQL", extra={"stage": "db_repo", "repo_id": repo_id})


def record_indexing_run(
    metrics: IndexingMetrics,
    status: str = "success",
    error_message: Optional[str] = None,
) -> None:
    """Records an indexing run telemetry row in PostgreSQL (fail-safe)."""
    if not postgres_client.is_ready:
        return

    try:
        with postgres_client.connection() as conn:
            if conn is None:
                return
            conn.execute(
                """
                INSERT INTO indexing_runs (
                    repo_id, request_id, status, files_scanned, files_indexed,
                    files_skipped, total_chunks, total_tokens,
                    embedding_duration_seconds, storage_duration_seconds,
                    total_duration_seconds, error_message
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    metrics.repo_id,
                    get_request_id(),
                    status,
                    metrics.files_scanned,
                    metrics.files_indexed,
                    metrics.files_skipped,
                    metrics.total_chunks,
                    metrics.total_tokens,
                    metrics.embedding_duration_seconds,
                    metrics.storage_duration_seconds,
                    metrics.total_duration_seconds,
                    error_message,
                ),
            )
            conn.commit()
            logger.info(
                "Indexing run recorded",
                extra={"stage": "db_indexing", "repo_id": metrics.repo_id, "status": status, "total_chunks": metrics.total_chunks},
            )
    except Exception:
        logger.exception("Failed to record indexing run in PostgreSQL", extra={"stage": "db_indexing", "repo_id": metrics.repo_id})
