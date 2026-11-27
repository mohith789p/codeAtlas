"""
Chat / RAG API Routes
=====================
HTTP endpoints for querying an indexed codebase with grounded citations.
"""

import logging
import time
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.exceptions.embedding import EmbeddingConfigurationError
from app.core.exceptions.retrieval import (
    GenerationAPIError,
    RetrievalError,
    UnsupportedQueryTypeError,
)
from app.core.logging import get_request_id
from app.db.relational_db.rag_audit_manager import record_rag_run
from app.models.retrieval import RAGResponse
from app.rag.citation_verifier import citation_verifier
from app.rag.service import rag_service
from app.utils.prompt_builder import GENERATION_FAILURE, INSUFFICIENT_CONTEXT
from app.workflows.chat import run_chat_workflow, stream_chat_workflow

router = APIRouter(tags=["Chat"])
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    """Request payload for codebase Q&A."""

    query: str = Field(..., min_length=1, description="User question about the repository")
    repo_id: str = Field(..., min_length=1, description="Repository identifier in 'owner/repo' format")
    mode: str = Field(default="hybrid", description="Retrieval mode: hybrid, dense, or fts")
    limit: int = Field(default=10, ge=1, le=50, description="Maximum number of context chunks")
    file_path_filter: Optional[str] = Field(default=None, description="Optional file path filter")
    language: Optional[str] = Field(default=None, description="Optional programming language filter")
    linkify: bool = Field(default=True, description="Convert verified citations to Markdown links")


def _classify_answer_status(answer: str) -> str:
    if answer == GENERATION_FAILURE:
        return "fallback"
    if answer == INSUFFICIENT_CONTEXT:
        return "insufficient_context"
    return "success"


@router.post(
    "/chat",
    response_model=RAGResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask a question about an indexed repository",
)
def chat(payload: ChatRequest, background_tasks: BackgroundTasks) -> RAGResponse:
    """Retrieves relevant code chunks, generates a grounded answer, and verifies citations."""
    req_id = get_request_id() or "-"
    logger.info(
        "Chat request received",
        extra={
            "stage": "route_chat",
            "repo_id": payload.repo_id,
            "mode": payload.mode,
            "limit": payload.limit,
            "query_chars": len(payload.query),
        },
    )
    try:
        response = run_chat_workflow(
            query=payload.query,
            repo_id=payload.repo_id,
            mode=payload.mode,
            limit=payload.limit,
            file_path_filter=payload.file_path_filter,
            language=payload.language,
            linkify=payload.linkify,
        )
        background_tasks.add_task(
            record_rag_run,
            request_id=req_id,
            repo_id=payload.repo_id,
            query=payload.query,
            mode=payload.mode,
            limit_requested=payload.limit,
            model=rag_service.generator.last_model_used,
            status=_classify_answer_status(response.answer),
            is_stream=False,
            file_path_filter=payload.file_path_filter,
            language_filter=payload.language,
            answer=response.answer,
            citations=response.citations,
            sources=response.sources,
            duration_ms=round(response.duration_seconds * 1000, 2),
        )
        return response
    except UnsupportedQueryTypeError as exc:
        logger.warning("Unsupported query type", extra={"stage": "route_chat", "error": str(exc)})
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except (EmbeddingConfigurationError, GenerationAPIError, RetrievalError) as exc:
        logger.exception("Chat request failed", extra={"stage": "route_chat", "repo_id": payload.repo_id})
        background_tasks.add_task(
            record_rag_run,
            request_id=req_id,
            repo_id=payload.repo_id,
            query=payload.query,
            mode=payload.mode,
            limit_requested=payload.limit,
            model=rag_service.generator.last_model_used,
            status="error",
            is_stream=False,
            file_path_filter=payload.file_path_filter,
            language_filter=payload.language,
            error_code=type(exc).__name__,
            error_message=str(exc),
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post(
    "/chat/stream",
    status_code=status.HTTP_200_OK,
    summary="Stream an answer about an indexed repository",
)
def chat_stream(payload: ChatRequest) -> StreamingResponse:
    """Streams generated answer tokens for a repository question."""
    req_id = get_request_id() or "-"
    start = time.perf_counter()
    logger.info(
        "Stream chat request received",
        extra={
            "stage": "route_chat_stream",
            "repo_id": payload.repo_id,
            "mode": payload.mode,
            "limit": payload.limit,
            "query_chars": len(payload.query),
        },
    )
    try:
        sources = []
        token_stream = stream_chat_workflow(
            query=payload.query,
            repo_id=payload.repo_id,
            mode=payload.mode,
            limit=payload.limit,
            file_path_filter=payload.file_path_filter,
            language=payload.language,
            sources_out=sources,
        )

        def audited_stream():
            chunks = []
            run_status = "success"
            err_code = None
            err_msg = None
            try:
                for token in token_stream:
                    chunks.append(token)
                    yield token
            except Exception as exc:
                run_status = "error"
                err_code = type(exc).__name__
                err_msg = str(exc)
                if not chunks:
                    yield GENERATION_FAILURE
                else:
                    raise
            finally:
                full_answer = "".join(chunks)
                if run_status != "error":
                    run_status = _classify_answer_status(full_answer)
                citations = (
                    citation_verifier.verify_citations(full_answer, payload.repo_id, sources)
                    if run_status == "success" and sources
                    else []
                )
                duration_ms = round((time.perf_counter() - start) * 1000, 2)
                logger.info(
                    "Stream audit completed",
                    extra={
                        "stage": "stream_audit",
                        "repo_id": payload.repo_id,
                        "status": run_status,
                        "source_count": len(sources),
                        "citation_count": len(citations),
                        "duration_ms": duration_ms,
                    },
                )
                record_rag_run(
                    request_id=req_id,
                    repo_id=payload.repo_id,
                    query=payload.query,
                    mode=payload.mode,
                    limit_requested=payload.limit,
                    model=rag_service.generator.last_model_used,
                    status=run_status,
                    is_stream=True,
                    file_path_filter=payload.file_path_filter,
                    language_filter=payload.language,
                    answer=full_answer,
                    citations=citations,
                    sources=sources,
                    error_code=err_code,
                    error_message=err_msg,
                    duration_ms=duration_ms,
                )

        return StreamingResponse(audited_stream(), media_type="text/plain")
    except UnsupportedQueryTypeError as exc:
        logger.warning("Unsupported query type", extra={"stage": "route_chat_stream", "error": str(exc)})
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except (EmbeddingConfigurationError, GenerationAPIError, RetrievalError) as exc:
        logger.exception("Stream chat request failed", extra={"stage": "route_chat_stream", "repo_id": payload.repo_id})
        record_rag_run(
            request_id=req_id,
            repo_id=payload.repo_id,
            query=payload.query,
            mode=payload.mode,
            limit_requested=payload.limit,
            model=rag_service.generator.last_model_used,
            status="error",
            is_stream=True,
            file_path_filter=payload.file_path_filter,
            language_filter=payload.language,
            error_code=type(exc).__name__,
            error_message=str(exc),
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
