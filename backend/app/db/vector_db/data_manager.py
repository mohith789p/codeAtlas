"""
LanceDB Data Manager
====================
Handles record operations: inserting, updating, and deleting code chunks and vectors.
"""

from typing import Any, Dict, List, Optional
import lancedb

from app.core.config import settings
from app.core.exceptions.database import VectorParityError
from app.models.indexing import CodeChunk
from app.integrations.lancedb.client import LanceDBClient
from app.db.vector_db.table_manager import get_or_create_table, table_exists


def repo_exists(
    table: Optional[lancedb.table.Table],
    repo_id: str,
) -> bool:
    """Returns True if at least one chunk is already stored for the given repo_id."""
    if table is None and not table_exists():
        return False

    target_table = table or get_or_create_table()
    escaped_id = LanceDBClient.escape_sql_literal(repo_id)
    try:
        rows = target_table.search().where(f"repo_id = '{escaped_id}'").limit(1).to_list()
        return len(rows) > 0
    except Exception:
        return False


def delete_data(
    table: Optional[lancedb.table.Table],
    field: str,
    value: str,
) -> None:
    """Deletes records matching a field equality condition (e.g. repo_id, chunk_id, file_path)."""
    target_table = table or get_or_create_table()
    try:
        escaped_val = LanceDBClient.escape_sql_literal(value)
        target_table.delete(f"{field} = '{escaped_val}'")
    except Exception:
        pass


def insert_data(
    table: Optional[lancedb.table.Table],
    repo_id: str,
    chunks: List[CodeChunk],
    vectors: List[List[float]],
) -> int:
    """
    Idempotently persists code chunks and their embeddings into LanceDB.
    Purges any previous records for the given repo_id before inserting new rows.
    """
    if not chunks:
        return 0

    if len(chunks) != len(vectors):
        raise VectorParityError(
            f"Mismatch between chunks count ({len(chunks)}) and vectors count ({len(vectors)})"
        )

    target_table = table or get_or_create_table()

    # Idempotence: purge previous records for this repository
    delete_data(target_table, "repo_id", repo_id)

    dimension = settings.embedding_dimension
    records: List[Dict[str, Any]] = []

    for chunk, vec in zip(chunks, vectors):
        if len(vec) != dimension:
            padded = vec + [0.0] * (dimension - len(vec))
            final_vec = padded[:dimension]
        else:
            final_vec = vec

        records.append({
            "chunk_id": chunk.chunk_id,
            "repo_id": chunk.repo_id,
            "vector": final_vec,
            "code_content": chunk.code,
            "context_header": chunk.context,
            "chunk_text": chunk.text,
            "file_path": chunk.metadata.file_path,
            "start_line": chunk.metadata.start_line,
            "end_line": chunk.metadata.end_line,
            "start_byte": chunk.metadata.start_byte,
            "end_byte": chunk.metadata.end_byte,
            "scope_breadcrumb": chunk.metadata.scope_path,
            "language": chunk.metadata.language,
            "scope_type": chunk.metadata.element_type,
            "token_count": chunk.token_count,
        })

    target_table.add(records)

    # Refresh full-text search index on code content
    try:
        target_table.create_fts_index(settings.fts_index_column, replace=True)
    except Exception:
        pass

    return len(records)
