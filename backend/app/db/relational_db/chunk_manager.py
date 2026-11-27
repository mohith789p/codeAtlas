"""Code Chunks & Backup Embeddings Manager."""

import logging
from typing import List, Optional, Sequence

from app.integrations.postgres.client import postgres_client
from app.models.indexing import CodeChunk

logger = logging.getLogger(__name__)


def replace_repo_chunks(
    repo_id: str,
    chunks: List[CodeChunk],
    vectors: Sequence[Sequence[float]],
    embedding_model: Optional[str] = None,
) -> None:
    """
    Replaces all stored chunks and backup embeddings for repo_id in PostgreSQL.
    Fail-safe: logs and returns if DB is unconfigured or errors.
    """
    if not postgres_client.is_ready:
        return

    try:
        rows = []
        for idx, chunk in enumerate(chunks):
            vec = list(vectors[idx]) if idx < len(vectors) and vectors[idx] is not None else None
            rows.append(
                (
                    chunk.chunk_id,
                    repo_id,
                    chunk.metadata.file_path,
                    chunk.metadata.start_line,
                    chunk.metadata.end_line,
                    chunk.metadata.start_byte,
                    chunk.metadata.end_byte,
                    chunk.metadata.scope_path,
                    chunk.metadata.language,
                    chunk.metadata.element_type,
                    chunk.token_count,
                    chunk.code,
                    chunk.context,
                    vec,
                    embedding_model,
                    len(vec) if vec is not None else None,
                )
            )

        with postgres_client.connection() as conn:
            if conn is None:
                return
            with conn.cursor() as cur:
                cur.execute("DELETE FROM code_chunks WHERE repo_id = %s", (repo_id,))
                if rows:
                    cur.executemany(
                        """
                        INSERT INTO code_chunks (
                            chunk_id, repo_id, file_path, start_line, end_line,
                            start_byte, end_byte, scope_path, language, element_type,
                            token_count, code, context, embedding, embedding_model, embedding_dim
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (chunk_id) DO UPDATE SET
                            repo_id = EXCLUDED.repo_id,
                            file_path = EXCLUDED.file_path,
                            start_line = EXCLUDED.start_line,
                            end_line = EXCLUDED.end_line,
                            start_byte = EXCLUDED.start_byte,
                            end_byte = EXCLUDED.end_byte,
                            scope_path = EXCLUDED.scope_path,
                            language = EXCLUDED.language,
                            element_type = EXCLUDED.element_type,
                            token_count = EXCLUDED.token_count,
                            code = EXCLUDED.code,
                            context = EXCLUDED.context,
                            embedding = EXCLUDED.embedding,
                            embedding_model = EXCLUDED.embedding_model,
                            embedding_dim = EXCLUDED.embedding_dim
                        """,
                        rows,
                    )
            conn.commit()
            logger.info(
                "Repo chunks persisted in PostgreSQL",
                extra={"stage": "db_chunks", "repo_id": repo_id, "chunk_count": len(rows)},
            )
    except Exception:
        logger.exception("Failed to persist chunks/embeddings in PostgreSQL", extra={"stage": "db_chunks", "repo_id": repo_id})
