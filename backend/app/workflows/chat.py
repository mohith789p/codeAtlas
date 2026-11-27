"""
Chat Workflow Orchestrator
==========================
Coordinates the end-to-end codebase Q&A pipeline through RAGService:
1. Retrieval (hybrid, dense, or full-text search)
2. Grounded generation (Gemini)
3. Citation verification and linkification
"""

from pathlib import Path
from typing import Iterator, Optional, Union

from app.models.retrieval import RAGResponse
from app.rag.service import RAGService, rag_service


class ChatWorkflow:
    """Orchestrates codebase question-answering and streaming responses."""

    def __init__(self, rag: Optional[RAGService] = None):
        self.rag = rag or rag_service

    def run(
        self,
        query: str,
        repo_id: str,
        mode: str = "hybrid",
        limit: int = 10,
        file_path_filter: Optional[str] = None,
        language: Optional[str] = None,
        rrf_k: int = 60,
        repo_root: Optional[Union[str, Path]] = None,
        linkify: bool = True,
    ) -> RAGResponse:
        """Executes the full RAG workflow and returns a verified RAGResponse."""
        return self.rag.ask(
            query=query,
            repo_id=repo_id,
            mode=mode,
            limit=limit,
            file_path_filter=file_path_filter,
            language=language,
            rrf_k=rrf_k,
            repo_root=repo_root,
            linkify=linkify,
        )

    def stream(
        self,
        query: str,
        repo_id: str,
        mode: str = "hybrid",
        limit: int = 10,
        file_path_filter: Optional[str] = None,
        language: Optional[str] = None,
        rrf_k: int = 60,
        sources_out: Optional[list] = None,
    ) -> Iterator[str]:
        """Streams generated answer tokens for a codebase query."""
        return self.rag.ask_stream(
            query=query,
            repo_id=repo_id,
            mode=mode,
            limit=limit,
            file_path_filter=file_path_filter,
            language=language,
            rrf_k=rrf_k,
            sources_out=sources_out,
        )


chat_workflow = ChatWorkflow()


def run_chat_workflow(
    query: str,
    repo_id: str,
    mode: str = "hybrid",
    limit: int = 10,
    file_path_filter: Optional[str] = None,
    language: Optional[str] = None,
    rrf_k: int = 60,
    repo_root: Optional[Union[str, Path]] = None,
    linkify: bool = True,
) -> RAGResponse:
    """Convenience entry point using the default ChatWorkflow instance."""
    return chat_workflow.run(
        query=query,
        repo_id=repo_id,
        mode=mode,
        limit=limit,
        file_path_filter=file_path_filter,
        language=language,
        rrf_k=rrf_k,
        repo_root=repo_root,
        linkify=linkify,
    )


def stream_chat_workflow(
    query: str,
    repo_id: str,
    mode: str = "hybrid",
    limit: int = 10,
    file_path_filter: Optional[str] = None,
    language: Optional[str] = None,
    rrf_k: int = 60,
    sources_out: Optional[list] = None,
) -> Iterator[str]:
    """Convenience streaming entry point using the default ChatWorkflow instance."""
    return chat_workflow.stream(
        query=query,
        repo_id=repo_id,
        mode=mode,
        limit=limit,
        file_path_filter=file_path_filter,
        language=language,
        rrf_k=rrf_k,
        sources_out=sources_out,
    )
