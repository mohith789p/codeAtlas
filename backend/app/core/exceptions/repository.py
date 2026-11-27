# ---------------------------------------------------------------------------
# Custom Exceptions
# ---------------------------------------------------------------------------

class RepositoryServiceError(Exception):
    """Base exception for all repository service errors."""
    pass


class InvalidRepositoryURLError(RepositoryServiceError):
    """Raised when repository URL validation or normalization fails."""
    pass


class RepositoryNotFoundError(RepositoryServiceError):
    """Raised when the repository cannot be found on GitHub."""
    pass


class RepositoryAccessError(RepositoryServiceError):
    """Raised when access to the repository is forbidden or unauthorized."""
    pass


class RateLimitExceededError(RepositoryServiceError):
    """Raised when GitHub API rate limits have been exceeded."""
    pass


class RepositoryDownloadError(RepositoryServiceError):
    """Raised when downloading or extracting repository source code fails."""
    pass