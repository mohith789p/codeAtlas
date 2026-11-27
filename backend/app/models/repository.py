from pydantic import BaseModel
from typing import Optional

# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

class RepositoryInfo(BaseModel):
    """Normalized GitHub repository identifier and details."""
    original_url: str
    normalized_url: str
    owner: str
    repo: str
    full_name: str


class RepositoryMetadata(BaseModel):
    """Structured metadata retrieved from the repository provider."""
    name: str
    full_name: str
    owner: str
    description: Optional[str] = None
    default_branch: str = "main"
    stars: int = 0
    forks: int = 0
    open_issues: int = 0
    language: Optional[str] = None
    size_kb: int = 0
    is_private: bool = False
    web_url: str
    clone_url: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    pushed_at: Optional[str] = None


class ExtractionResult(BaseModel):
    """Summary of the downloaded and extracted source code."""
    extract_path: str
    files_extracted: int
    total_size_bytes: int
    commit_ref: str


class RepositoryResult(BaseModel):
    """Comprehensive result containing info, metadata, and extracted code path."""
    info: RepositoryInfo
    metadata: RepositoryMetadata
    extraction: ExtractionResult