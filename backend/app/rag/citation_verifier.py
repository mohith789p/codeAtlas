
"""Citation verification and anti-hallucination service."""

from pathlib import Path
from typing import List, Optional, Set, Tuple, Union

from app.core.config import settings
from app.models.retrieval import Citation, RAGResponse, SearchResult
from app.utils.prompt_builder import CITATION_TAG_REGEX


class CitationVerifier:
    """Verifies citations against retrieved context and repository files."""

    def __init__(self, storage_root: Optional[Union[str, Path]] = None):
        self.storage_root = Path(storage_root or settings.storage_root)

    @staticmethod
    def _normalize_path(path: str) -> str:
        return path.strip().replace("\\", "/").lstrip("/").lstrip("./")

    @staticmethod
    def _invalidate(citation: Citation) -> Citation:
        citation.is_verified, citation.confidence = False, 0.0
        citation.snippet = citation.url = None
        return citation

    def extract_citations(self, text: str) -> List[Citation]:
        """Extract and normalize citation tags from LLM output."""
        citations = []
        for match in CITATION_TAG_REGEX.finditer(text or ""):
            start, end = sorted((
                int(match.group("start")),
                int(match.group("end") or match.group("start")),
            ))
            citations.append(Citation(
                file_path=self._normalize_path(match.group("file")),
                start_line=max(1, start),
                end_line=max(1, end),
                raw_text=match.group(0),
                is_verified=False,
                confidence=1.0,
            ))
        return citations

    def _resolve_repo_root(self, repo_id: str, repo_root: Optional[Union[str, Path]] = None) -> Path:
        return Path(repo_root or self.storage_root / repo_id).resolve()

    @staticmethod
    def _find_context_match(citation: Citation, context_chunks: List[SearchResult]) -> Optional[SearchResult]:
        return next((
            chunk for chunk in context_chunks
            if (path := CitationVerifier._normalize_path(chunk.metadata.file_path)) == citation.file_path 
                or path.endswith("/" + citation.file_path)
        ), None)

    def _reanchor_citation(self, citation: Citation, chunk: Optional[SearchResult]) -> None:
        if not chunk:
            return

        meta = chunk.metadata
        if (
            abs(citation.start_line - meta.start_line) <= 10
            and abs(citation.end_line - meta.end_line) <= 10
            and (citation.start_line, citation.end_line)
            != (meta.start_line, meta.end_line)
        ):
            citation.start_line, citation.end_line = meta.start_line, meta.end_line
            citation.confidence = 0.9

    def verify_citation(self, citation: Citation, repo_id: str, context_chunks: List[SearchResult], repo_root: Optional[Union[str, Path]] = None) -> Citation:
        """Verify a citation against context, disk, and line boundaries."""
        verified = citation.model_copy()
        self._reanchor_citation(verified, self._find_context_match(citation, context_chunks))

        target = (self._resolve_repo_root(repo_id, repo_root) / verified.file_path).resolve()
        if not target.exists():
            candidate = Path(verified.file_path).resolve()
            if candidate.exists():
                target = candidate

        if not target.is_file():
            return self._invalidate(verified)

        try:
            lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return self._invalidate(verified)

        total = len(lines)
        if not total or verified.start_line > total:
            return self._invalidate(verified)

        start, end = max(1, verified.start_line), min(verified.end_line, total)
        end = max(start, end)

        verified.start_line, verified.end_line = start, end
        verified.snippet = "\n".join(lines[start - 1:end])
        verified.is_verified = True
        verified.url = f"file:///{target.as_posix()}#L{start}-L{end}"
        return verified

    def verify_citations(self, answer: str, repo_id: str, context_chunks: List[SearchResult], repo_root: Optional[Union[str, Path]] = None) -> List[Citation]:
        """Extract, verify, and deduplicate citations."""
        seen: Set[Tuple[str, int, int]] = set()
        citations = []

        for citation in self.extract_citations(answer):
            verified = self.verify_citation(citation, repo_id, context_chunks, repo_root)
            key = (verified.file_path, verified.start_line, verified.end_line)
            if key not in seen:
                seen.add(key)
                citations.append(verified)

        return citations

    @staticmethod
    def linkify_answer(answer: str, verified_citations: List[Citation]) -> str:
        """Convert verified citation tags into Markdown file links."""
        for citation in verified_citations:
            if citation.is_verified and citation.url and citation.raw_text:
                answer = answer.replace(citation.raw_text, f"[{citation.raw_text}]({citation.url})" )

        return answer

    def verify_response(self, response: RAGResponse, repo_root: Optional[Union[str, Path]] = None, linkify: bool = True) -> RAGResponse:
        """Verify citations and return the updated RAG response."""
        citations = self.verify_citations(response.answer, response.repo_id, response.sources, repo_root)

        return RAGResponse(
            answer=self.linkify_answer(response.answer, citations) if linkify else response.answer,
            repo_id=response.repo_id,
            query=response.query,
            citations=citations,
            sources=response.sources,
            duration_seconds=response.duration_seconds,
        )


# Default singleton instance
citation_verifier = CitationVerifier()
