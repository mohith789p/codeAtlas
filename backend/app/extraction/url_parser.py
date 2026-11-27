"""
URL Service
===========
Handles GitHub repository URL validation and normalization.
"""

import re
from urllib.parse import urlparse

from app.core.exceptions.repository import InvalidRepositoryURLError
from app.models.repository import RepositoryInfo


def validate_and_normalize_url(raw_url: str) -> RepositoryInfo:
    """
    Validates a repository URL and normalizes it to https://github.com/{owner}/{repo}.

    Handles:
    - Leading and trailing whitespace
    - Missing scheme (e.g., github.com/owner/repo -> https://github.com/owner/repo)
    - .git suffix removal
    - Redundant subpaths (e.g., /tree/main, /blob/master)
    - Query parameters and fragments
    """
    if not raw_url or not isinstance(raw_url, str):
        raise InvalidRepositoryURLError("Repository URL must be a non-empty string.")

    trimmed = raw_url.strip()
    if not trimmed:
        raise InvalidRepositoryURLError("Repository URL cannot be empty or blank.")

    # Auto-prepend https:// if scheme is missing
    url_to_parse = trimmed
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+\-.]*://", trimmed):
        url_to_parse = f"https://{trimmed}"

    try:
        parsed = urlparse(url_to_parse)
    except Exception as e:
        raise InvalidRepositoryURLError(f"Invalid URL syntax: {e}") from e

    # Protocol validation
    if parsed.scheme.lower() not in ("http", "https"):
        raise InvalidRepositoryURLError(
            f"Unsupported protocol '{parsed.scheme}'. Only HTTP and HTTPS are supported."
        )

    # Domain validation
    hostname = (parsed.hostname or "").lower()
    if hostname not in ("github.com", "www.github.com"):
        raise InvalidRepositoryURLError(
            f"Invalid domain '{hostname}'. Only GitHub repositories (github.com) are supported."
        )

    # Extract path segments
    path_segments = [seg for seg in parsed.path.split("/") if seg]
    if len(path_segments) < 2:
        raise InvalidRepositoryURLError(
            "Incomplete GitHub URL. Expected format: https://github.com/{owner}/{repo}"
        )

    owner = path_segments[0].strip()
    repo_raw = path_segments[1].strip()

    # Strip .git suffix
    repo = re.sub(r"\.git$", "", repo_raw, flags=re.IGNORECASE)

    # Validate names and characters
    if owner in (".", "..") or repo in (".", ".."):
        raise InvalidRepositoryURLError("Repository and owner names cannot be '.' or '..'.")

    if not re.match(r"^[a-zA-Z0-9_\-\.]+$", owner) or not re.match(r"^[a-zA-Z0-9_\-\.]+$", repo):
        raise InvalidRepositoryURLError(
            f"Invalid characters in repository path: owner='{owner}', repo='{repo}'."
        )

    normalized_url = f"https://github.com/{owner}/{repo}"
    full_name = f"{owner}/{repo}"

    return RepositoryInfo(
        original_url=raw_url,
        normalized_url=normalized_url,
        owner=owner,
        repo=repo,
        full_name=full_name,
    )
