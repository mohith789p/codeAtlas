"""
LanceDB Table Manager
=====================
Defines schemas, initializes, drops, and verifies tables in LanceDB.
"""

from typing import Optional
import lancedb
import pyarrow as pa

from app.core.config import settings
from app.integrations.lancedb.client import LanceDBClient, lancedb_client


def get_code_chunk_schema(dimension: Optional[int] = None) -> pa.Schema:
    """Defines the strict Apache Arrow schema for code chunks in LanceDB."""
    dim = dimension or settings.embedding_dimension
    return pa.schema([
        pa.field("chunk_id", pa.string()),
        pa.field("repo_id", pa.string()),
        pa.field("vector", pa.list_(pa.float32(), dim)),
        pa.field("code_content", pa.string()),
        pa.field("context_header", pa.string()),
        pa.field("chunk_text", pa.string()),
        pa.field("file_path", pa.string()),
        pa.field("start_line", pa.int32()),
        pa.field("end_line", pa.int32()),
        pa.field("start_byte", pa.int32()),
        pa.field("end_byte", pa.int32()),
        pa.field("scope_breadcrumb", pa.string()),
        pa.field("language", pa.string()),
        pa.field("scope_type", pa.string()),
        pa.field("token_count", pa.int32()),
    ])


def table_exists(
    db: Optional[lancedb.DBConnection] = None,
    table_name: str = settings.table_name,
    client: Optional[LanceDBClient] = None,
) -> bool:
    """Checks whether the table currently exists in LanceDB."""
    if db is not None:
        return table_name in db.table_names()
    return (client or lancedb_client).table_exists(table_name=table_name)


def get_or_create_table(
    db: Optional[lancedb.DBConnection] = None,
    table_name: str = settings.table_name,
    schema: Optional[pa.Schema] = None,
    client: Optional[LanceDBClient] = None,
) -> lancedb.table.Table:
    """Retrieves an existing table or creates it using the Arrow schema."""
    target_schema = schema or get_code_chunk_schema()
    if db is not None:
        if table_name in db.table_names():
            return db.open_table(table_name)
        return db.create_table(table_name, schema=target_schema, mode="create")
    return (client or lancedb_client).get_or_create_table(
        schema=target_schema,
        table_name=table_name,
    )


def drop_table(
    db: Optional[lancedb.DBConnection] = None,
    table_name: str = settings.table_name,
    client: Optional[LanceDBClient] = None,
) -> bool:
    """Drops the table from LanceDB if it exists. Returns True if dropped, False otherwise."""
    if db is not None:
        if table_name in db.table_names():
            db.drop_table(table_name)
            return True
        return False
    return (client or lancedb_client).drop_table(table_name=table_name)