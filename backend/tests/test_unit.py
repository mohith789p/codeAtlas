"""Unit tests: pure logic for URL parsing, filtering, chunking, embeddings, and citations."""

import math
import pytest

from app.common.embedder import EmbeddingService
from app.core.exceptions.repository import InvalidRepositoryURLError
from app.core.exceptions.retrieval import GenerationAPIError
from app.db.vector_db.search_service import _extract_scores
from app.extraction.url_parser import validate_and_normalize_url
from app.ingestion.chunker import chunk_source_file
from app.ingestion.file_filter import filter_repository_files
from app.models.indexing import CodeMetadata
from app.models.retrieval import RAGResponse, SearchResult
from app.rag.citation_verifier import CitationVerifier
from app.rag.generator import GenerationService
from app.utils.prompt_builder import CITATION_TAG_REGEX


def test_validate_and_normalize_url_valid():
    info = validate_and_normalize_url("github.com/octocat/Hello-World.git?tab=readme")
    assert info.owner == "octocat"
    assert info.repo == "Hello-World"
    assert info.full_name == "octocat/Hello-World"
    assert info.normalized_url == "https://github.com/octocat/Hello-World"


@pytest.mark.parametrize("bad_url", ["", "https://gitlab.com/user/repo", "https://github.com/onlyuser"])
def test_validate_and_normalize_url_invalid(bad_url):
    with pytest.raises(InvalidRepositoryURLError):
        validate_and_normalize_url(bad_url)


def test_filter_and_chunk_repository_files(tmp_path):
    (tmp_path / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
    (tmp_path / "main.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    (tmp_path / "ignored.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "image.bin").write_bytes(b"\x00\x01\x02\x03")

    valid, skipped = filter_repository_files(tmp_path)
    valid_paths = {f.relative_path for f in valid}

    assert "main.py" in valid_paths
    assert "ignored.py" not in valid_paths
    assert "image.bin" not in valid_paths
    assert len(skipped) >= 2

    chunks = chunk_source_file(repo_id="owner/repo", file_info=valid[0])
    assert len(chunks) >= 1
    assert chunks[0].metadata.start_line == 1
    assert chunks[0].metadata.language == "python"


def test_embedding_l2_normalization():
    normed = EmbeddingService._normalize_l2([3.0, 4.0])
    assert math.isclose(math.hypot(*normed), 1.0, rel_tol=1e-6)


def test_citation_verifier_validates_on_disk_range(tmp_path):
    repo_dir = tmp_path / "owner" / "repo"
    repo_dir.mkdir(parents=True)
    (repo_dir / "app.py").write_text("line1\nline2\nline3\n", encoding="utf-8")

    source = SearchResult(
        chunk_id="c1",
        repo_id="owner/repo",
        code="line1\nline2",
        metadata=CodeMetadata(
            file_path="app.py",
            start_line=1,
            end_line=2,
            start_byte=0,
            end_byte=11,
            language="python",
        ),
        score=0.9,
    )
    response = RAGResponse(
        answer="See [app.py:1-2].",
        repo_id="owner/repo",
        query="where?",
        sources=[source],
    )

    verifier = CitationVerifier(storage_root=tmp_path)
    verified = verifier.verify_response(response, repo_root=repo_dir, linkify=True)

    assert len(verified.citations) == 1
    assert verified.citations[0].is_verified is True
    assert "file:///" in verified.answer


def test_extract_scores_hybrid_dense_and_fts():
    primary, vec, kw, rrf = _extract_scores(
        {"_distance": 0.25, "_score": float("nan"), "_relevance_score": 0.032787},
        "hybrid",
    )
    assert primary == 0.032787
    assert vec == 0.8
    assert kw is None
    assert rrf == 0.032787

    p_dense, v_dense, k_dense, r_dense = _extract_scores({"_distance": 0.0}, "dense")
    assert p_dense == 1.0
    assert v_dense == 1.0
    assert k_dense is None
    assert r_dense is None

    p_fts, v_fts, k_fts, r_fts = _extract_scores({"_score": 4.25}, "fts")
    assert p_fts == 4.25
    assert v_fts is None
    assert k_fts == 4.25
    assert r_fts is None


def test_citation_regex_supports_spaces_and_unicode_dash():
    text = "See [AI TextSummarizer/app.py:5\u201115] and [PromptPlayground/app.py:271-279]."
    matches = [m.groupdict() for m in CITATION_TAG_REGEX.finditer(text)]
    assert matches == [
        {"file": "AI TextSummarizer/app.py", "start": "5", "end": "15"},
        {"file": "PromptPlayground/app.py", "start": "271", "end": "279"},
    ]


def test_generate_stream_raises_generation_api_error_on_failure():
    class FailingClient:
        api_key = "k"

        def generate_content_stream(self, **kwargs):
            raise RuntimeError("429 Too Many Requests")

    svc = GenerationService(client=FailingClient(), fallback_models=[])
    chunk = SearchResult(
        chunk_id="c1",
        repo_id="owner/repo",
        code="x = 1",
        metadata=CodeMetadata(
            file_path="app.py",
            start_line=1,
            end_line=1,
            start_byte=0,
            end_byte=5,
            language="python",
        ),
        score=0.9,
    )
    with pytest.raises(GenerationAPIError, match="429 Too Many Requests"):
        list(svc.generate_stream("what is x?", [chunk]))


def test_generation_service_fallback_array_and_non_retryable():
    class FallbackClient:
        api_key = "k"

        def __init__(self):
            self.calls = []

        def generate_content(self, model, **kwargs):
            self.calls.append(model)
            if model == "m1":
                raise GenerationAPIError("rate limit", status_code=429, retryable=True)
            return "ok from m2"

        def generate_content_stream(self, model, **kwargs):
            self.calls.append(model)
            if model == "m1":
                raise GenerationAPIError("rate limit", status_code=429, retryable=True)
            return iter(["hello ", "from m2"])

    chunk = SearchResult(
        chunk_id="c1",
        repo_id="owner/repo",
        code="x = 1",
        metadata=CodeMetadata(
            file_path="app.py",
            start_line=1,
            end_line=1,
            start_byte=0,
            end_byte=5,
            language="python",
        ),
        score=0.9,
    )

    client = FallbackClient()
    svc = GenerationService(model="m1", fallback_models=["m2", "m3"], client=client)
    assert svc.generate("what is x?", [chunk]) == "ok from m2"
    assert svc.last_model_used == "m2"
    assert client.calls == ["m1", "m2"]

    client.calls.clear()
    assert "".join(svc.generate_stream("what is x?", [chunk])) == "hello from m2"
    assert svc.last_model_used == "m2"
    assert client.calls == ["m1", "m2"]

    class BadRequestClient:
        api_key = "k"

        def __init__(self):
            self.calls = []

        def generate_content_stream(self, model, **kwargs):
            self.calls.append(model)
            raise GenerationAPIError("bad request", status_code=400, retryable=False)

    bad_client = BadRequestClient()
    bad_svc = GenerationService(model="m1", fallback_models=["m2"], client=bad_client)
    with pytest.raises(GenerationAPIError, match="bad request"):
        list(bad_svc.generate_stream("what is x?", [chunk]))
    assert bad_client.calls == ["m1"]
