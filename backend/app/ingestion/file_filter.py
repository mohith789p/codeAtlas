"""
File Filtering Service
======================
Semantic, code-level filtering for repository indexing.
Ensures only human-written, indexable source files proceed to the chunker.
"""

import hashlib
import os
from pathlib import Path
from typing import List, Optional, Tuple
import pathspec

from app.core.exceptions.indexing import RepositoryPathNotFoundError
from app.models.indexing import FileMetadata
from app.utils.exclusion_rules import EXCLUDED_DIRECTORIES, EXCLUDED_FILES, EXCLUDED_SUFFIXES
from app.utils.language_config import EXTENSION_TO_LANGUAGE

# ASCII printable chars + whitespace (tab, newline, carriage return, backspace)
TEXT_CHARS = set(range(32, 127)) | {8, 9, 10, 13}


def is_binary_content(sample: bytes) -> bool:
    """Detects binary files by checking for null bytes or a high ratio of non-text characters."""
    if not sample:
        return False
    return b"\x00" in sample or (sum(b not in TEXT_CHARS for b in sample) / len(sample)) > 0.30


def is_minified(sample_text: str) -> bool:
    """Detects minified code when average line length of leading lines exceeds 300 chars."""
    lines = [line.strip() for line in sample_text.splitlines()[:10] if line.strip()]
    return bool(lines) and (sum(len(line) for line in lines) / len(lines) > 300)


def load_repo_gitignore(repo_root: Path) -> Optional[pathspec.PathSpec]:
    """Loads and compiles .gitignore patterns if present at the repository root."""
    try:
        return pathspec.PathSpec.from_lines("gitignore", (repo_root / ".gitignore").read_text("utf-8", errors="ignore").splitlines())
    except OSError:
        return None


def check_file_skip_reason(path: Path, rel_path: str, max_size: int, gitignore: Optional[pathspec.PathSpec] = None) -> Tuple[Optional[str], int, str]:
    """
    Evaluates fast metadata-level filters (extension, lockfiles, minified suffix, gitignore, file size).
    Returns (skip_reason, file_size, language). If eligible for deep content analysis, skip_reason is None.
    """
    name, ext = path.name.lower(), path.suffix.lower()

    language = EXTENSION_TO_LANGUAGE.get(ext)
    if not language:
        return f"unmapped extension '{ext}'", 0, ""
    if name in EXCLUDED_FILES:
        return "lockfile excluded", 0, ""
    if any(name.endswith(sfx) for sfx in EXCLUDED_SUFFIXES):
        return "minified/generated suffix", 0, ""
    if gitignore and gitignore.match_file(rel_path):
        return "matched .gitignore", 0, ""

    try:
        size = path.stat().st_size
    except OSError:
        return "unable to access file", 0, ""

    if size == 0:
        return "empty file (0 bytes)", 0, ""
    if size > max_size:
        return f"exceeds max size ({size} bytes)", size, ""

    return None, size, language


def analyze_file(path: Path) -> Tuple[Optional[str], int, Optional[str]]:
    """Inspects file content: detects binary/minified code, computes SHA-256 hash, and counts lines."""
    try:
        with path.open("rb") as f:
            sample = f.read(8192)
            if is_binary_content(sample):
                return None, 0, "binary content detected"
            if is_minified(sample.decode("utf-8", errors="replace")):
                return None, 0, "minified/bundled code"

            hasher = hashlib.sha256(sample)
            total_lines = sample.count(b"\n")
            last_byte = sample[-1:]

            while chunk := f.read(65536):
                hasher.update(chunk)
                total_lines += chunk.count(b"\n")
                last_byte = chunk[-1:]

            line_count = total_lines if last_byte == b"\n" else total_lines + 1
            return hasher.hexdigest(), line_count, None
    except OSError:
        return None, 0, "unable to read file"


def filter_repository_files(repo_root: Path, max_file_size_bytes: int = 5 * 1024 * 1024) -> Tuple[List[FileMetadata], List[str]]:
    """Recursively walks repository, filtering out ignored, oversized, binary, and generated files."""
    if not repo_root.exists() or not repo_root.is_dir():
        raise RepositoryPathNotFoundError(f"Repository root directory does not exist or is not a directory: {repo_root}")

    max_size = max_file_size_bytes
    gitignore = load_repo_gitignore(repo_root)
    valid_files: List[FileMetadata] = []
    skipped: List[str] = []

    for root, dirs, files in os.walk(repo_root):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRECTORIES and not d.startswith(".")]

        for filename in files:
            path = Path(root) / filename
            rel_path = path.relative_to(repo_root).as_posix()

            skip_reason, size, language = check_file_skip_reason(path, rel_path, max_size, gitignore)
            if skip_reason:
                skipped.append(f"{rel_path}: {skip_reason}")
                continue

            file_hash, line_count, reason = analyze_file(path)
            if reason or not file_hash:
                skipped.append(f"{rel_path}: {reason}")
                continue

            valid_files.append(
                FileMetadata(
                    relative_path=rel_path,
                    absolute_path=path,
                    language=language,
                    size_bytes=size,
                    line_count=line_count,
                    content_hash=file_hash,
                )
            )

    return valid_files, skipped