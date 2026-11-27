"""
Custom exceptions for the Retrieval Service & Search Pipeline.
"""


from typing import Optional


class RetrievalError(Exception):
    """Base exception for all retrieval and search pipeline errors."""
    pass


class InvalidQueryError(RetrievalError, ValueError):
    """Raised when a search query is malformed, empty, or missing required parameters."""
    pass


class HybridQueryError(InvalidQueryError):
    """Raised when hybrid search is requested without both vector and text queries."""
    pass


class UnsupportedQueryTypeError(RetrievalError, ValueError):
    """Raised when an unrecognized query type or search mode is requested."""
    pass


class GenerationError(RetrievalError):
    """Base exception for all LLM answer generation errors."""
    pass


class GenerationAPIError(GenerationError):
    """Raised when the generation API fails or rate limits."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        retryable: bool = True,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable
