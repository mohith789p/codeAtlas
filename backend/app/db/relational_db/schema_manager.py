"""PostgreSQL Table & Schema Manager."""

from pathlib import Path
from typing import Optional

from app.integrations.postgres.client import PostgresClient, postgres_client

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def init_relational_tables(client: Optional[PostgresClient] = None) -> None:
    """Applies schema.sql when the PostgreSQL client pool is ready."""
    db = client or postgres_client
    if not db.is_ready:
        return
    ddl = _SCHEMA_PATH.read_text(encoding="utf-8")
    db.execute_ddl(ddl)
