"""
Custom exceptions for the Vector Database & Storage layer.
"""


class DatabaseError(Exception):
    """Base exception for all database and storage errors."""
    pass


class VectorParityError(DatabaseError, ValueError):
    """Raised when there is a count mismatch between code chunks and generated embedding vectors."""
    pass


class DatabaseConnectionError(DatabaseError):
    """Raised when establishing a connection to the database fails."""
    pass


class TableNotFoundError(DatabaseError):
    """Raised when an operation targets a database table that does not exist."""
    pass
