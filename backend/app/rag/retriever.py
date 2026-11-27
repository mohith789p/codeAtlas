"""
Retrieval Service Orchestrator
==============================
Coordinates code retrieval across dense vector search, full-text keyword search,
and hybrid search (RRF fusion) using Gemini embeddings and LanceDB storage.
"""

from typing import List, Optional
import lancedb

from app.core.exceptions.retrieval import UnsupportedQueryTypeError
from app.models.retrieval import SearchResult
from app.common.embedder import EmbeddingService, embedding_service
from app.db.vector_db.search_service import search


class RetrievalService:
    """
    High-level orchestrator service for code search and RAG retrieval.
    """

    def __init__(
        self,
        embedder: Optional[EmbeddingService] = None,
        table: Optional[lancedb.table.Table] = None,
    ):
        self.embedder = embedder or embedding_service
        self.table = table

    def retrieve_content(
        self,
        query: str,
        repo_id: Optional[str] = None,
        mode: str = "hybrid",
        limit: int = 10,
        file_path_filter: Optional[str] = None,
        language: Optional[str] = None,
        rrf_k: int = 60,
    ) -> List[SearchResult]:
        """
        Executes code retrieval using the specified search mode:
        - "hybrid": Dense Gemini embeddings + LanceDB FTS (RRF fusion)
        - "dense" / "vector": Pure semantic vector similarity search
        - "fts" / "keyword": Pure Tantivy BM25 full-text keyword search
        """
        clean_query = (query or "").strip()
        if not clean_query:
            return []

        search_mode = mode.lower().strip()

        if search_mode in ("dense", "vector"):
            query_vector = self.embedder.embed_query(clean_query)
            return search(
                query=query_vector,
                query_type="vector",
                repo_id=repo_id,
                limit=limit,
                file_path_filter=file_path_filter,
                language=language,
                table=self.table,
            )

        if search_mode in ("fts", "keyword", "bm25"):
            return search(
                query=clean_query,
                query_type="fts",
                repo_id=repo_id,
                limit=limit,
                file_path_filter=file_path_filter,
                language=language,
                table=self.table,
            )

        if search_mode == "hybrid":
            query_vector = self.embedder.embed_query(clean_query)
            hybrid_query = {
                "vector": query_vector,
                "text": clean_query,
            }
            return search(
                query=hybrid_query,
                query_type="hybrid",
                repo_id=repo_id,
                limit=limit,
                file_path_filter=file_path_filter,
                language=language,
                rrf_k=rrf_k,
                table=self.table,
            )

        raise UnsupportedQueryTypeError(f"Unsupported search mode: {mode}")

    @staticmethod
    def format_retrieved_context(results: List[SearchResult]) -> str:
        """
        Formats retrieved SearchResult chunks into markdown context snippets
        with precise line numbers and scope breadcrumbs for LLM synthesis.
        """
        if not results:
            return "No relevant code snippets found in repository."

        formatted_snippets: List[str] = []
        for idx, res in enumerate(results, start=1):
            meta = res.metadata
            scope_info = f" | Scope: {meta.scope_path}" if meta.scope_path else ""
            lang_info = f" | Language: {meta.language}" if meta.language and meta.language != "unknown" else ""

            header = f"--- [Source {idx}]: {meta.file_path} (Lines {meta.start_line}-{meta.end_line}){scope_info}{lang_info} ---"

            parts = [header]
            if res.context and res.context.strip():
                parts.append(res.context.strip())
            parts.append(res.code)

            formatted_snippets.append("\n".join(parts))

        return "\n\n".join(formatted_snippets)


# Default singleton instance
retrieval_service = RetrievalService()
