
import math
from typing import Any, Dict, List, Literal, Optional, Tuple
import lancedb
from lancedb.rerankers import RRFReranker

from app.core.exceptions.retrieval import HybridQueryError, UnsupportedQueryTypeError
from app.models.indexing import CodeMetadata
from app.models.retrieval import SearchResult
from app.integrations.lancedb.client import LanceDBClient
from app.db.vector_db.table_manager import get_or_create_table


def build_where_clause(
    repo_id: Optional[str] = None,
    file_path_filter: Optional[str] = None,
    language: Optional[str] = None,
) -> Optional[str]:
    clauses = []

    if repo_id:
        clauses.append(f"repo_id = '{LanceDBClient.escape_sql_literal(repo_id.strip())}'")
    if language:
        clauses.append(f"lower(language) = '{LanceDBClient.escape_sql_literal(language.strip().lower())}'")
    if file_path_filter:
        path = LanceDBClient.escape_sql_literal(file_path_filter.strip().replace("\\", "/"))
        clauses.append(
            f"file_path LIKE '{path}'" if "%" in path or "_" in path
            else f"file_path LIKE '{path}%'" if path.endswith("/")
            else f"(file_path = '{path}' OR file_path LIKE '{path}/%')"
        )

    return " AND ".join(clauses) or None


def _finite_float(value: Any) -> Optional[float]:
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (TypeError, ValueError):
        return None


def _extract_scores(
    row: Dict[str, Any],
    match_type: str,
) -> Tuple[float, Optional[float], Optional[float], Optional[float]]:
    raw_dist = _finite_float(row.get("_distance"))
    vector_score = round(1 / (1 + max(0.0, raw_dist)), 6) if raw_dist is not None else None

    raw_fts = _finite_float(row.get("_score"))
    keyword_score = round(raw_fts, 6) if raw_fts is not None else None

    raw_rrf = _finite_float(row.get("_relevance_score"))
    rrf_score = round(raw_rrf, 6) if raw_rrf is not None else None

    fallback = _finite_float(row.get("score"))
    if match_type == "hybrid":
        primary = next((s for s in (rrf_score, vector_score, keyword_score, fallback) if s is not None), 0.0)
        return primary, vector_score, keyword_score, rrf_score
    if match_type == "dense":
        primary = next((s for s in (vector_score, fallback) if s is not None), 0.0)
        return primary, vector_score if vector_score is not None else fallback, None, None
    primary = next((s for s in (keyword_score, fallback) if s is not None), 0.0)
    return primary, None, keyword_score if keyword_score is not None else fallback, None


def _row_to_search_result(row: Dict[str, Any], match_type: str) -> SearchResult:
    metadata = CodeMetadata(
        file_path=str(row.get("file_path", "")),
        start_line=int(row.get("start_line", 1)),
        end_line=int(row.get("end_line", 1)),
        start_byte=int(row.get("start_byte", 0)),
        end_byte=int(row.get("end_byte", 0)),
        scope_path=str(row.get("scope_path") or row.get("scope_breadcrumb", "")),
        language=str(row.get("language", "unknown")),
        element_type=str(row.get("element_type") or row.get("scope_type", "block")),
    )
    score, vector_score, keyword_score, rrf_score = _extract_scores(row, match_type)

    return SearchResult(
        chunk_id=str(row.get("chunk_id", "")),
        repo_id=str(row.get("repo_id", "")),
        code=str(row.get("code") or row.get("code_content", "")),
        context=str(row.get("context") or row.get("context_header", "")),
        text=str(row.get("text") or row.get("chunk_text", "")),
        token_count=int(row.get("token_count", 0)),
        metadata=metadata,
        score=score,
        vector_score=vector_score,
        keyword_score=keyword_score,
        rrf_score=rrf_score,
        search_type=match_type,
    )

QueryType = Literal["hybrid", "vector", "fts"]


def _execute_search(
    query: Any,
    match_type: str,
    repo_id: Optional[str],
    limit: int,
    file_path_filter: Optional[str],
    language: Optional[str],
    table: Optional[lancedb.table.Table],
    query_type: QueryType,
    rrf_k: int = 60,
) -> List[SearchResult]:
    target = table or get_or_create_table()

    if query_type == "hybrid":
        builder = (
            target.search(query_type="hybrid")
            .vector(query["vector"])
            .text(query["text"])
            .rerank(reranker=RRFReranker(K=rrf_k, return_score="all"))
        )
    elif query_type == "vector":
        builder = target.search(query, query_type="vector")
    else:
        builder = target.search(query, query_type="fts")

    where = build_where_clause(repo_id, file_path_filter, language)
    if where:
        builder = builder.where(where)

    return [
        _row_to_search_result(row, match_type)
        for row in builder.limit(limit).to_list()
    ]


def search(
    query: Any,
    query_type: QueryType = "hybrid",
    repo_id: Optional[str] = None,
    limit: int = 10,
    file_path_filter: Optional[str] = None,
    language: Optional[str] = None,
    rrf_k: int = 60,
    table: Optional[lancedb.table.Table] = None,
) -> List[SearchResult]:
    """Executes hybrid, vector, or full-text search in LanceDB."""

    if query_type == "hybrid":
        if not isinstance(query, dict) or "vector" not in query or "text" not in query:
            raise HybridQueryError("Hybrid search requires both vector and text queries")

    elif query_type not in ("vector", "fts"):
        raise UnsupportedQueryTypeError(f"Unsupported query type: {query_type}")

    match_type = {"hybrid": "hybrid", "vector": "dense", "fts": "fts"}[query_type]

    try:
        return _execute_search(
            query=query, match_type=match_type, repo_id=repo_id, 
            limit=limit, file_path_filter=file_path_filter, language=language, 
            table=table, query_type=query_type, rrf_k=rrf_k,
        )
    except Exception as exc:
        if query_type == "hybrid" and (
            "inverted index" in str(exc).lower() or "fts" in str(exc).lower()
        ):
            return _execute_search(
                query=query["vector"], match_type="dense", repo_id=repo_id,
                limit=limit, file_path_filter=file_path_filter,
                language=language, table=table, query_type="vector",
            )
        raise