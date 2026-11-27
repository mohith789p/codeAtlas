"""
Custom exceptions for the Code Indexing & Storage Service.
"""


class IndexingError(Exception):
    """Base exception for all indexing pipeline errors."""
    pass


class RepositoryPathNotFoundError(IndexingError):
    """Raised when the specified repository root directory does not exist or is not a directory."""
    pass


class NoIndexableFilesError(IndexingError):
    """Raised when a repository contains zero valid human-written source files to index."""
    pass
