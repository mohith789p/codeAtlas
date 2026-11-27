"""
PostgreSQL Integration Client
=============================
Encapsulates psycopg_pool.ConnectionPool lifecycle and raw connection access,
matching the decoupled client pattern used by gemini, github, and lancedb.
"""

from contextlib import contextmanager
import logging
from typing import Iterator, Optional

from psycopg import Connection
from psycopg_pool import ConnectionPool

logger = logging.getLogger(__name__)


class PostgresClient:
    """Thin, injectable wrapper around psycopg_pool.ConnectionPool."""

    def __init__(self) -> None:
        self._pool: Optional[ConnectionPool] = None

    @property
    def is_ready(self) -> bool:
        return self._pool is not None

    def open(self, database_url: str, min_size: int = 1, max_size: int = 10) -> bool:
        """Opens the connection pool. Returns False when database_url is empty or unreachable."""
        if not database_url or not database_url.strip():
            logger.info("DATABASE_URL not configured; PostgreSQL persistence disabled", extra={"stage": "db_init"})
            return False

        if self._pool is not None:
            return True

        try:
            self._pool = ConnectionPool(
                conninfo=database_url,
                min_size=min_size,
                max_size=max_size,
                open=True,
            )
            logger.info("PostgreSQL pool initialized", extra={"stage": "db_init", "max_size": max_size})
            return True
        except Exception:
            logger.exception("Failed to initialize PostgreSQL pool; continuing without relational DB", extra={"stage": "db_init"})
            if self._pool is not None:
                self._pool.close()
                self._pool = None
            return False

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None
            logger.info("PostgreSQL pool closed", extra={"stage": "db_shutdown"})

    def execute_ddl(self, ddl: str) -> None:
        """Executes a DDL script inside a transaction."""
        with self.connection() as conn:
            if conn is None:
                return
            conn.execute(ddl)
            conn.commit()

    @contextmanager
    def connection(self) -> Iterator[Optional[Connection]]:
        if self._pool is None:
            yield None
            return
        with self._pool.connection() as conn:
            yield conn


postgres_client = PostgresClient()
