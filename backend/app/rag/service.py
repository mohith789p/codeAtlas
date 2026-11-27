"""
RAG Service Orchestrator
========================
Coordinates end-to-end Retrieval-Augmented Generation:
1. Code retrieval (hybrid, dense vector, or full-text search)
2. Grounded answer generation (Google Gemini)
3. Citation verification and Markdown linkification
"""

import logging
from pathlib import Path
import time
from typing import Iterator, List, Optional, Union

from app.models.retrieval import RAGResponse, SearchResult
from app.rag.citation_verifier import CitationVerifier, citation_verifier
from app.rag.generator import GenerationService, generator
from app.rag.retriever import RetrievalService, retrieval_service

logger = logging.getLogger(__name__)


class RAGService:
    """High-level orchestrator service for codebase retrieval and grounded Q&A."""

    def __init__(self, retriever: Optional[RetrievalService] = None, generation_service: Optional[GenerationService] = None, verifier: Optional[CitationVerifier] = None):
        self.retriever = retriever or retrieval_service
        self.generator = generation_service or generator
        self.verifier = verifier or citation_verifier

    def retrieve(
        self, query: str, repo_id: Optional[str] = None, mode: str = "hybrid",
        limit: int = 10, file_path_filter: Optional[str] = None, language: Optional[str] = None, rrf_k: int = 60,
    ) -> List[SearchResult]:
        """Retrieves relevant code chunks for a query."""
        return self.retriever.retrieve_content(
            query=query,
            repo_id=repo_id,
            mode=mode,
            limit=limit,
            file_path_filter=file_path_filter,
            language=language,
            rrf_k=rrf_k,
        )

    def ask(
        self, query: str, repo_id: str, mode: str = "hybrid",
        limit: int = 10, file_path_filter: Optional[str] = None,
        language: Optional[str] = None, rrf_k: int = 60,
        repo_root: Optional[Union[str, Path]] = None,
        linkify: bool = True,
    ) -> RAGResponse:
        """
        Executes the full RAG pipeline for a user question:
        1. Retrieves relevant code chunks.
        2. Generates a grounded answer with citations.
        3. Verifies citations against the retrieved context and repository files.
        """
        retrieve_start = time.perf_counter()
        context_chunks = self.retrieve(
            query=query,
            repo_id=repo_id,
            mode=mode,
            limit=limit,
            file_path_filter=file_path_filter,
            language=language,
            rrf_k=rrf_k,
        )
        logger.info(
            "Retrieval completed",
            extra={
                "stage": "retrieve",
                "repo_id": repo_id,
                "mode": mode,
                "chunk_count": len(context_chunks),
                "duration_ms": round((time.perf_counter() - retrieve_start) * 1000, 2),
            },
        )
        raw_response = self.generator.generate_response(
            query=query,
            repo_id=repo_id,
            context_chunks=context_chunks,
        )
        verify_start = time.perf_counter()
        verified_response = self.verifier.verify_response(
            response=raw_response,
            repo_root=repo_root,
            linkify=linkify,
        )
        logger.info(
            "Citation verification completed",
            extra={
                "stage": "verify",
                "repo_id": repo_id,
                "citation_count": len(verified_response.citations),
                "answer_chars": len(verified_response.answer),
                "duration_ms": round((time.perf_counter() - verify_start) * 1000, 2),
            },
        )
        return verified_response

    def ask_stream(
        self, query: str, repo_id: str, mode: str = "hybrid",
        limit: int = 10, file_path_filter: Optional[str] = None,
        language: Optional[str] = None, rrf_k: int = 60,
        sources_out: Optional[List[SearchResult]] = None,
    ) -> Iterator[str]:
        """Retrieves context chunks and streams the generated answer."""
        retrieve_start = time.perf_counter()
        context_chunks = self.retrieve(
            query=query,
            repo_id=repo_id,
            mode=mode,
            limit=limit,
            file_path_filter=file_path_filter,
            language=language,
            rrf_k=rrf_k,
        )
        if sources_out is not None:
            sources_out.extend(context_chunks)
        logger.info(
            "Retrieval completed for stream",
            extra={
                "stage": "retrieve",
                "repo_id": repo_id,
                "mode": mode,
                "chunk_count": len(context_chunks),
                "duration_ms": round((time.perf_counter() - retrieve_start) * 1000, 2),
            },
        )
        return self.generator.generate_stream(
            query=query,
            context_chunks=context_chunks,
        )


rag_service = RAGService()
