"""
GitHub Integration Client
=========================
Encapsulates all HTTP communication with GitHub REST API and archive endpoints.
"""

from pathlib import Path
from typing import Any, Dict, Optional
import httpx

from app.core.config import settings
from app.core.exceptions.repository import (
    RateLimitExceededError,
    RepositoryAccessError,
    RepositoryDownloadError,
    RepositoryNotFoundError,
)


class GitHubClient:
    """HTTP client wrapper for GitHub repository metadata and archive downloads."""

    def __init__(
        self,
        api_base: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        api_timeout: Optional[float] = None,
        download_timeout: Optional[float] = None,
    ):
        self.api_base = (api_base or settings.github_api_base).rstrip("/")
        self.headers = headers or settings.default_headers
        self.api_timeout = api_timeout if api_timeout is not None else settings.api_timeout
        self.download_timeout = (
            download_timeout if download_timeout is not None else settings.download_timeout
        )

    def get_repository(
        self,
        owner: str,
        repo: str,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Fetches repository JSON payload from the GitHub REST API."""
        request_timeout = timeout if timeout is not None else self.api_timeout
        url = f"{self.api_base}/repos/{owner}/{repo}"

        try:
            with httpx.Client(timeout=request_timeout, follow_redirects=True) as client:
                response = client.get(url, headers=self.headers)
        except httpx.RequestError as exc:
            raise RepositoryAccessError(f"Network error connecting to GitHub: {exc}") from exc

        if response.status_code == 200:
            return response.json()

        if response.status_code == 404:
            raise RepositoryNotFoundError(
                f"Repository '{owner}/{repo}' not found on GitHub. Verify it exists and is public."
            )

        if response.status_code == 403:
            if (
                response.headers.get("x-ratelimit-remaining") == "0"
                or "rate limit" in response.text.lower()
            ):
                raise RateLimitExceededError("GitHub API rate limit exceeded.")
            raise RepositoryAccessError(f"Access forbidden (403): {response.text}")

        if response.status_code == 401:
            raise RepositoryAccessError("Unauthorized access to repository (401).")

        raise RepositoryAccessError(
            f"GitHub API request failed with status {response.status_code}: {response.text}"
        )

    def download_archive(
        self,
        owner: str,
        repo: str,
        ref: str,
        output_path: Path,
        timeout: Optional[float] = None,
    ) -> None:
        """Streams a repository zipball archive for a branch/ref to disk."""
        request_timeout = timeout if timeout is not None else self.download_timeout
        url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{ref}.zip"

        try:
            with httpx.Client(timeout=request_timeout, follow_redirects=True) as client:
                with client.stream("GET", url, headers=self.headers) as response:
                    if response.status_code == 404:
                        raise RepositoryNotFoundError(
                            "Repository archive not found. The repository may be empty or the branch does not exist."
                        )
                    if response.status_code != 200:
                        raise RepositoryDownloadError(
                            f"Archive download failed with status {response.status_code}"
                        )
                    with open(output_path, "wb") as f:
                        for chunk in response.iter_bytes(chunk_size=65536):
                            f.write(chunk)
        except httpx.RequestError as exc:
            raise RepositoryDownloadError(f"Network error downloading archive: {exc}") from exc


github_client = GitHubClient()
