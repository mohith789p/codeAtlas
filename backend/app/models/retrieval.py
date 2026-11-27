"""
Retrieval & RAG Data Models
===========================
Pydantic contracts for search results, citations, and RAG answer synthesis.
"""

from typing import List, Optional
from pydantic import BaseModel, Field

from app.models.indexing import CodeMetadata


class SearchResult(BaseModel):
    """A retrieved code chunk matching a search query with citation metadata and score."""
    chunk_id: str
    repo_id: str
    code: str
    context: str = ""
    text: str = ""
    token_count: int = 0
    metadata: CodeMetadata
    score: float
    vector_score: Optional[float] = None
    keyword_score: Optional[float] = None
    rrf_score: Optional[float] = None
    search_type: str = Field(
        default="hybrid",
        description="Retrieval origin (hybrid, dense, fts)"
    )

class SearchQuery(BaseModel):
    """Parameters for a code retrieval or search request."""
    query: str = Field(min_length=1, description="User search query or question")
    repo_id: Optional[str] = Field(default=None, description="Repository identifier in 'owner/repo' format")
    search_type: str = Field(default="hybrid", description="Search strategy (hybrid, dense, fts)")
    limit: int = Field(default=10, ge=1, le=100, description="Maximum number of chunks to return")
    file_filter: Optional[str] = Field(default=None, description="Optional path prefix or glob pattern")
    language: Optional[str] = Field(default=None, description="Optional programming language filter")

class Citation(BaseModel):
    """Extracted citation coordinate from LLM response with verification state."""
    file_path: str = Field(description="Relative file path within repository")
    start_line: int = Field(ge=1, description="1-indexed starting line number")
    end_line: int = Field(ge=1, description="1-indexed ending line number")
    raw_text: str = Field(default="", description="Original citation tag text e.g. [path:L1-L10]")
    is_verified: bool = Field(default=False, description="Whether citation coordinates were validated on disk")
    url: Optional[str] = Field(default=None, description="Interactive IDE/file link e.g. file:///path#L1-L10")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score of line anchoring")
    snippet: Optional[str] = Field(default=None, description="Source code excerpt from verified line range")

class RAGResponse(BaseModel):
    """Synthesized RAG answer with verified citations and grounded context."""
    answer: str = Field(description="Synthesized markdown response from LLM")
    repo_id: str = Field(description="Target repository identifier")
    query: str = Field(description="Original user query")
    citations: List[Citation] = Field(default_factory=list, description="Verified file citations")
    sources: List[SearchResult] = Field(default_factory=list, description="Grounded search result chunks used")
    duration_seconds: float = Field(default=0.0, ge=0.0, description="Total generation duration")
