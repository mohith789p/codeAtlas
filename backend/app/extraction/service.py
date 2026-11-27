"""
Extraction Service Orchestrator
===============================
Coordinates repository URL validation, metadata retrieval, and source code
downloading/extraction across the extraction submodules.
"""

from pathlib import Path
from typing import Optional, Union

from app.core.config import settings
from app.extraction.downloader import download_and_extract_repository
from app.extraction.metadata import get_repository_metadata
from app.extraction.url_parser import validate_and_normalize_url
from app.integrations.github.client import GitHubClient, github_client
from app.models.repository import ExtractionResult, RepositoryInfo, RepositoryMetadata, RepositoryResult


class ExtractionService:
    """High-level orchestrator service for GitHub repository extraction."""

    def __init__(
        self,
        storage_root: Optional[Union[str, Path]] = None,
        github: Optional[GitHubClient] = None,
    ):
        self.storage_root = Path(storage_root) if storage_root else settings.storage_root
        self.github = github or github_client

    def validate_url(self, raw_url: str) -> RepositoryInfo:
        """Validates and normalizes a GitHub repository URL."""
        return validate_and_normalize_url(raw_url)

    def get_metadata(
        self,
        owner: str,
        repo: str,
        timeout: Optional[float] = None,
    ) -> RepositoryMetadata:
        """Retrieves repository metadata from GitHub."""
        return get_repository_metadata(
            owner=owner,
            repo=repo,
            timeout=timeout,
            client=self.github,
        )

    def download_and_extract(
        self,
        owner: str,
        repo: str,
        destination_dir: Optional[Union[str, Path]] = None,
        ref: str = "main",
    ) -> ExtractionResult:
        """Downloads and extracts repository source code to local storage."""
        return download_and_extract_repository(
            owner=owner,
            repo=repo,
            destination_dir=destination_dir,
            ref=ref,
            storage_root=self.storage_root,
            client=self.github,
        )

    def extract_repository(
        self,
        raw_url: str,
        destination_dir: Optional[Union[str, Path]] = None,
        ref: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> RepositoryResult:
        """
        Executes the full extraction pipeline for a repository URL:
        1. Validates and normalizes the URL.
        2. Fetches repository metadata.
        3. Downloads and extracts source code for the target ref/default branch.
        """
        info = self.validate_url(raw_url)
        metadata = self.get_metadata(owner=info.owner, repo=info.repo, timeout=timeout)
        target_ref = ref or metadata.default_branch
        extraction = self.download_and_extract(
            owner=info.owner,
            repo=info.repo,
            destination_dir=destination_dir,
            ref=target_ref,
        )
        return RepositoryResult(info=info, metadata=metadata, extraction=extraction)


extraction_service = ExtractionService()
