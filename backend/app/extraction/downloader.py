"""
Download Service
================
Handles downloading repository source code archives via GitHubClient and safe extraction.
"""

import shutil
import zipfile
import tempfile
from pathlib import Path
from typing import Optional, Tuple, Union

from app.core.config import settings
from app.core.exceptions.repository import RepositoryDownloadError
from app.integrations.github.client import GitHubClient, github_client
from app.models.repository import ExtractionResult


def _should_skip_member(member: zipfile.ZipInfo) -> bool:
    """Determines whether a file or directory should be skipped during extraction."""
    parts = Path(member.filename).parts
    if any(part in settings.ignored_directories for part in parts):
        return True
    if not member.is_dir():
        if Path(member.filename).suffix.lower() in settings.ignored_extensions:
            return True
        if member.file_size > settings.max_file_size_bytes:
            return True
    return False


def _safe_extract_zip(zip_path: Path, target_dir: Path) -> Tuple[int, int]:
    """Safely extracts a zip archive, preventing Zip Slip and applying in-flight file filters."""
    with tempfile.TemporaryDirectory() as extract_temp:
        temp_path = Path(extract_temp).resolve()
        file_count = 0
        total_bytes = 0

        with zipfile.ZipFile(zip_path, "r") as archive:
            for member in archive.infolist():
                if not (temp_path / member.filename).resolve().is_relative_to(temp_path):
                    raise RepositoryDownloadError(f"Suspicious path in archive: '{member.filename}'")
                if _should_skip_member(member):
                    continue
                archive.extract(member, temp_path)
                if not member.is_dir():
                    file_count += 1
                    total_bytes += member.file_size

        items = list(temp_path.iterdir())
        source_dir = items[0] if len(items) == 1 and items[0].is_dir() else temp_path

        shutil.rmtree(target_dir, ignore_errors=True)
        target_dir.mkdir(parents=True, exist_ok=True)
        for item in source_dir.iterdir():
            shutil.move(str(item), str(target_dir / item.name))

        return file_count, total_bytes


def download_and_extract_repository(
    owner: str,
    repo: str,
    destination_dir: Optional[Union[str, Path]] = None,
    ref: str = "main",
    storage_root: Optional[Union[str, Path]] = None,
    timeout: Optional[float] = None,
    client: Optional[GitHubClient] = None,
) -> ExtractionResult:
    """Downloads and extracts a repository archive for the specified branch/ref."""
    target_path = Path(
        destination_dir or (Path(storage_root or settings.storage_root) / owner / repo)
    ).resolve()
    gh = client or github_client

    with tempfile.TemporaryDirectory() as temp_dir:
        zip_path = Path(temp_dir) / "repo.zip"
        gh.download_archive(owner=owner, repo=repo, ref=ref, output_path=zip_path, timeout=timeout)
        file_count, total_bytes = _safe_extract_zip(zip_path, target_path)

    return ExtractionResult(
        extract_path=str(target_path),
        files_extracted=file_count,
        total_size_bytes=total_bytes,
        commit_ref=ref,
    )
