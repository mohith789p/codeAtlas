"""
Custom exceptions for the Embedding Service.
"""


class EmbeddingError(Exception):
    """Base exception for all embedding service errors."""
    pass


class EmbeddingConfigurationError(EmbeddingError):
    """Raised when embedding configuration is missing or invalid (e.g., missing API key)."""
    pass


class EmbeddingAPIError(EmbeddingError):
    """Raised when external embedding API calls fail or retries are exhausted."""
    pass
