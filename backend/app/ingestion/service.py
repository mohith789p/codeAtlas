"""
Ingestion Service Orchestrator
==============================
Coordinates the end-to-end code processing and indexing pipeline:
1. File Filtering (semantic code screening)
2. Syntax Chunking (language-aware chunking with citations)
3. Embedding Generation (Google Gemini embeddings)
4. Vector Storage (LanceDB persistent storage)
"""

import time
from pathlib import Path
from typing import List, Optional, Union
import lancedb

from app.common.embedder import EmbeddingService, embedding_service
from app.core.config import settings
from app.ingestion.chunker import chunk_source_file
from app.ingestion.file_filter import filter_repository_files
from app.models.indexing import CodeChunk, IndexingMetrics
from app.db.relational_db.chunk_manager import replace_repo_chunks
from app.db.vector_db.data_manager import insert_data


class IngestionService:
    """High-level orchestrator service for repository code ingestion and indexing."""

    def __init__(self, embedder: Optional[EmbeddingService] = None):
        self.embedder = embedder or embedding_service

    def ingest_repository(
        self,
        owner: str,
        repo: str,
        repo_root: Union[str, Path],
        table: Optional[lancedb.table.Table] = None,
    ) -> IndexingMetrics:
        """
        Executes the full ingestion pipeline on a local repository directory:
        1. Filters files to exclude binaries, minified code, and noise.
        2. Chunks code files at syntax boundaries.
        3. Computes vector embeddings via Gemini.
        4. Persists chunks and vectors into LanceDB.
        """
        total_start = time.perf_counter()
        repo_id = f"{owner}/{repo}"
        root_path = Path(repo_root).resolve()

        valid_files, skipped_files = filter_repository_files(
            root_path,
            max_file_size_bytes=settings.max_file_size_bytes,
        )

        all_chunks: List[CodeChunk] = []
        for file_info in valid_files:
            all_chunks.extend(chunk_source_file(repo_id=repo_id, file_info=file_info))

        embed_start = time.perf_counter()
        vectors = self.embedder.embed_documents([chunk.text for chunk in all_chunks])
        embedding_duration = round(time.perf_counter() - embed_start, 3)

        storage_start = time.perf_counter()
        insert_data(
            table=table,
            repo_id=repo_id,
            chunks=all_chunks,
            vectors=vectors,
        )
        replace_repo_chunks(
            repo_id=repo_id,
            chunks=all_chunks,
            vectors=vectors,
            embedding_model=settings.gemini_embedding_model,
        )
        storage_duration = round(time.perf_counter() - storage_start, 3)

        total_duration = round(time.perf_counter() - total_start, 3)
        total_tokens = sum(chunk.token_count for chunk in all_chunks)

        return IndexingMetrics(
            repo_id=repo_id,
            files_scanned=len(valid_files) + len(skipped_files),
            files_indexed=len(valid_files),
            files_skipped=len(skipped_files),
            total_chunks=len(all_chunks),
            total_tokens=total_tokens,
            embedding_duration_seconds=embedding_duration,
            storage_duration_seconds=storage_duration,
            total_duration_seconds=total_duration,
        )


ingestion_service = IngestionService()
