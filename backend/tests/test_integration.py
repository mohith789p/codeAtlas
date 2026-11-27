"""Integration tests: service & workflow pipelines with mocked external APIs."""

import zipfile
from typing import Any
from unittest.mock import MagicMock

from app.core.config import settings
from app.extraction.service import ExtractionService
from app.ingestion.service import IngestionService
from app.rag.citation_verifier import CitationVerifier
from app.rag.generator import GenerationService
from app.rag.retriever import RetrievalService
from app.rag.service import RAGService
from app.db.vector_db.search_service import search
from app.workflows.indexing import IndexingWorkflow


class _FakeSearchQuery:
    def __init__(self, rows):
        self._rows = rows
        self._limit = len(rows)

    def where(self, *_args, **_kwargs):
        return self

    def limit(self, n):
        self._limit = n
        return self

    def to_list(self):
        return [{**r, "_distance": 0.1} for r in self._rows[: self._limit]]


class _FakeLanceTable:
    def __init__(self):
        self.rows = []

    def delete(self, _expr):
        self.rows.clear()

    def add(self, records):
        self.rows.extend(records)

    def create_fts_index(self, *_args, **_kwargs):
        pass

    def search(self, *_args, **_kwargs):
        return _FakeSearchQuery(self.rows)


def _create_sample_repo_zip(output_path):
    with zipfile.ZipFile(output_path, "w") as zf:
        zf.writestr("demo-main/hello.py", "def hello():\n    return 'world'\n")


def test_extraction_service_with_mocked_github(tmp_path):
    gh = MagicMock()
    gh.get_repository.return_value = {
        "name": "demo",
        "full_name": "octocat/demo",
        "owner": {"login": "octocat"},
        "default_branch": "main",
        "html_url": "https://github.com/octocat/demo",
        "clone_url": "https://github.com/octocat/demo.git",
    }
    gh.download_archive.side_effect = lambda owner, repo, ref, output_path, timeout=None: _create_sample_repo_zip(output_path)

    service = ExtractionService(storage_root=tmp_path / "repos", github=gh)
    result = service.extract_repository("https://github.com/octocat/demo")

    assert result.info.full_name == "octocat/demo"
    assert result.extraction.files_extracted == 1
    assert (tmp_path / "repos" / "octocat" / "demo" / "hello.py").exists()


def test_ingestion_and_rag_pipeline_with_temp_lancedb(tmp_path):
    repo_dir = tmp_path / "octocat" / "demo"
    repo_dir.mkdir(parents=True)
    (repo_dir / "hello.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")

    dim = settings.embedding_dimension
    unit_vec = [1.0] + [0.0] * (dim - 1)

    embedder = MagicMock()
    embedder.embed_documents.side_effect = lambda texts: [unit_vec for _ in texts]
    embedder.embed_query.return_value = unit_vec

    table: Any = _FakeLanceTable()

    metrics = IngestionService(embedder=embedder).ingest_repository(
        owner="octocat",
        repo="demo",
        repo_root=repo_dir,
        table=table,
    )
    assert metrics.files_indexed == 1
    assert metrics.total_chunks >= 1

    results = search(query=unit_vec, query_type="vector", repo_id="octocat/demo", table=table)
    assert len(results) >= 1
    assert results[0].metadata.file_path == "hello.py"

    groq = MagicMock()
    groq.generate_content.return_value = "Returns 'world' [hello.py:1-2]."

    rag = RAGService(
        retriever=RetrievalService(embedder=embedder, table=table),
        generation_service=GenerationService(client=groq),
        verifier=CitationVerifier(storage_root=tmp_path),
    )
    answer = rag.ask(query="What does hello do?", repo_id="octocat/demo", mode="dense", repo_root=repo_dir)

    assert len(answer.citations) == 1
    assert answer.citations[0].is_verified is True


def test_indexing_workflow_skips_if_already_indexed(tmp_path):
    gh = MagicMock()
    gh.get_repository.return_value = {
        "name": "demo",
        "full_name": "octocat/demo",
        "owner": {"login": "octocat"},
        "default_branch": "main",
        "html_url": "https://github.com/octocat/demo",
        "clone_url": "https://github.com/octocat/demo.git",
    }

    table: Any = _FakeLanceTable()
    table.rows.append({"repo_id": "octocat/demo", "chunk_id": "c1"})

    ingestion = MagicMock()
    workflow = IndexingWorkflow(
        extraction=ExtractionService(storage_root=tmp_path, github=gh),
        ingestion=ingestion,
    )
    result = workflow.run("https://github.com/octocat/demo", table=table)

    assert result.already_indexed is True
    gh.download_archive.assert_not_called()
    ingestion.ingest_repository.assert_not_called()
