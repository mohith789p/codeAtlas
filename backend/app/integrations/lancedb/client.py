"""
LanceDB Integration Client
==========================
Encapsulates LanceDB connection management, table lifecycle, and SQL literal escaping.
"""

from pathlib import Path
from typing import Optional
import lancedb
import pyarrow as pa

from app.core.config import settings


class LanceDBClient:
    """Thin, injectable wrapper around LanceDB connection and table operations."""

    def __init__(
        self,
        uri: Optional[Path] = None,
        default_table_name: Optional[str] = None,
    ):
        self.uri = Path(uri) if uri else settings.lancedb_uri
        self.default_table_name = default_table_name or settings.table_name
        self._connection: Optional[lancedb.DBConnection] = None

    def connect(self, uri: Optional[Path] = None) -> lancedb.DBConnection:
        """Establishes and caches a connection to the local LanceDB directory."""
        if uri is not None:
            db_path = Path(uri).resolve()
            db_path.mkdir(parents=True, exist_ok=True)
            return lancedb.connect(str(db_path))

        if self._connection is None:
            db_path = self.uri.resolve()
            db_path.mkdir(parents=True, exist_ok=True)
            self._connection = lancedb.connect(str(db_path))
        return self._connection

    def table_exists(self, table_name: Optional[str] = None) -> bool:
        target = table_name or self.default_table_name
        return target in self.connect().table_names()

    def get_or_create_table(
        self,
        schema: pa.Schema,
        table_name: Optional[str] = None,
    ) -> lancedb.table.Table:
        target = table_name or self.default_table_name
        client = self.connect()
        if target in client.table_names():
            return client.open_table(target)
        return client.create_table(target, schema=schema, mode="create")

    def drop_table(self, table_name: Optional[str] = None) -> bool:
        target = table_name or self.default_table_name
        client = self.connect()
        if target in client.table_names():
            client.drop_table(target)
            return True
        return False

    @staticmethod
    def escape_sql_literal(value: str) -> str:
        """Escapes single quotes to prevent injection in LanceDB SQL filter clauses."""
        return value.replace("'", "''")


lancedb_client = LanceDBClient()
