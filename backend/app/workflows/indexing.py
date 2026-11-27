"""
Indexing Workflow Orchestrator
==============================
Coordinates the end-to-end repository indexing pipeline across:
1. ExtractionService (URL validation, GitHub metadata, archive download/extraction)
2. IngestionService (file filtering, chunking, embedding, LanceDB storage)
"""

from pathlib import Path
from typing import Optional, Union
import lancedb
from pydantic import BaseModel

from app.extraction.service import ExtractionService, extraction_service
from app.ingestion.service import IngestionService, ingestion_service
from app.models.indexing import IndexingMetrics
from app.models.repository import ExtractionResult, RepositoryResult
from app.db.relational_db.repo_manager import record_indexing_run, upsert_repository
from app.db.vector_db.data_manager import repo_exists


class IndexingWorkflowResult(BaseModel):
    """Combined output of repository extraction and code ingestion."""

    repository: RepositoryResult
    metrics: IndexingMetrics
    already_indexed: bool = False


class IndexingWorkflow:
    """Orchestrates extraction and ingestion for a target repository URL."""

    def __init__(
        self,
        extraction: Optional[ExtractionService] = None,
        ingestion: Optional[IngestionService] = None,
    ):
        self.extraction = extraction or extraction_service
        self.ingestion = ingestion or ingestion_service

    def run(
        self,
        raw_url: str,
        destination_dir: Optional[Union[str, Path]] = None,
        ref: Optional[str] = None,
        timeout: Optional[float] = None,
        table: Optional[lancedb.table.Table] = None,
    ) -> IndexingWorkflowResult:
        """
        Executes extraction followed by ingestion for a repository URL.
        If the repository is already indexed in storage, skips download and ingestion.
        """
        info = self.extraction.validate_url(raw_url)
        if repo_exists(table=table, repo_id=info.full_name):
            metadata = self.extraction.get_metadata(
                owner=info.owner,
                repo=info.repo,
                timeout=timeout,
            )
            extract_path = Path(
                destination_dir or (self.extraction.storage_root / info.owner / info.repo)
            ).resolve()
            repo_result = RepositoryResult(
                info=info,
                metadata=metadata,
                extraction=ExtractionResult(
                    extract_path=str(extract_path),
                    files_extracted=0,
                    total_size_bytes=0,
                    commit_ref=ref or metadata.default_branch,
                ),
            )
            return IndexingWorkflowResult(
                repository=repo_result,
                metrics=IndexingMetrics(repo_id=info.full_name),
                already_indexed=True,
            )

        repo_result = self.extraction.extract_repository(
            raw_url=raw_url,
            destination_dir=destination_dir,
            ref=ref,
            timeout=timeout,
        )
        upsert_repository(
            repo_id=repo_result.info.full_name,
            repo_url=raw_url,
            default_branch=repo_result.metadata.default_branch,
            local_path=repo_result.extraction.extract_path,
            status="indexing",
        )
        try:
            metrics = self.ingestion.ingest_repository(
                owner=repo_result.info.owner,
                repo=repo_result.info.repo,
                repo_root=repo_result.extraction.extract_path,
                table=table,
            )
        except Exception as exc:
            upsert_repository(repo_id=repo_result.info.full_name, status="failed")
            record_indexing_run(IndexingMetrics(repo_id=repo_result.info.full_name), status="failed", error_message=str(exc))
            raise

        upsert_repository(
            repo_id=repo_result.info.full_name,
            repo_url=raw_url,
            default_branch=repo_result.metadata.default_branch,
            local_path=repo_result.extraction.extract_path,
            status="ready",
            total_files=metrics.files_indexed,
            total_chunks=metrics.total_chunks,
            total_tokens=metrics.total_tokens,
        )
        record_indexing_run(metrics, status="success")
        return IndexingWorkflowResult(repository=repo_result, metrics=metrics)


indexing_workflow = IndexingWorkflow()


def run_indexing_workflow(
    raw_url: str,
    destination_dir: Optional[Union[str, Path]] = None,
    ref: Optional[str] = None,
    timeout: Optional[float] = None,
    table: Optional[lancedb.table.Table] = None,
) -> IndexingWorkflowResult:
    """Convenience entry point using the default IndexingWorkflow instance."""
    return indexing_workflow.run(
        raw_url=raw_url,
        destination_dir=destination_dir,
        ref=ref,
        timeout=timeout,
        table=table,
    )
