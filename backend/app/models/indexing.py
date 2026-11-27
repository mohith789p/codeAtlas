"""
Indexing Data Models
====================
Pydantic schemas and metadata contracts for the Code Processing & Indexing Pipeline.
"""

from pathlib import Path
from pydantic import BaseModel, Field


class CodeMetadata(BaseModel):
    """Accurate coordinates and contextual breadcrumbs for code citations."""
    file_path: str = Field(description="Relative path of file within repository")
    start_line: int = Field(ge=1, description="1-indexed starting line number")
    end_line: int = Field(ge=1, description="1-indexed ending line number")
    start_byte: int = Field(ge=0, description="Start byte offset in file")
    end_byte: int = Field(ge=0, description="End byte offset in file")
    scope_path: str = Field(
        default="",
        description="Hierarchical syntax scope path, e.g. 'Class::method'"
    )
    language: str = Field(default="unknown", description="Programming language identifier")
    element_type: str = Field(
        default="block",
        description="Type of code element (class, function, method, block, module)"
    )


class CodeChunk(BaseModel):
    """An individual syntax-coherent code unit prepared for embedding and retrieval."""
    chunk_id: str = Field(description="Deterministic SHA-256 identifier for chunk deduplication")
    repo_id: str = Field(description="Repository identifier in 'owner/repo' format")
    code: str = Field(description="Exact raw code text within the citation boundary")
    context: str = Field(
        default="",
        description="Surrounding context (scope declarations, imports) attached for embedding"
    )
    text: str = Field(
        description="Full text passed to embedding model (context_header + code_content)"
    )
    metadata: CodeMetadata
    token_count: int = Field(default=0, ge=0, description="Estimated token count for chunk")


class FileMetadata(BaseModel):
    """Metadata for a source file verified as valid human-written code for indexing."""
    relative_path: str
    absolute_path: Path
    language: str
    size_bytes: int
    line_count: int
    content_hash: str


class IndexingMetrics(BaseModel):
    """Performance telemetry and audit statistics for a repository indexing job."""
    repo_id: str
    files_scanned: int = 0
    files_indexed: int = 0
    files_skipped: int = 0
    total_chunks: int = 0
    total_tokens: int = 0
    embedding_duration_seconds: float = 0.0
    storage_duration_seconds: float = 0.0
    total_duration_seconds: float = 0.0
