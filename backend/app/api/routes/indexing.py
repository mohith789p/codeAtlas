"""
Indexing API Routes
===================
HTTP endpoints for extracting and indexing GitHub repositories.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.exceptions.database import DatabaseError
from app.core.exceptions.embedding import EmbeddingAPIError, EmbeddingConfigurationError
from app.core.exceptions.indexing import IndexingError
from app.core.exceptions.repository import (
    InvalidRepositoryURLError,
    RateLimitExceededError,
    RepositoryAccessError,
    RepositoryDownloadError,
    RepositoryNotFoundError,
)
from app.workflows.indexing import IndexingWorkflowResult, run_indexing_workflow

router = APIRouter(tags=["Indexing"])


class IndexRepositoryRequest(BaseModel):
    """Request payload for indexing a GitHub repository."""

    url: str = Field(..., min_length=1, description="GitHub repository URL")
    ref: Optional[str] = Field(default=None, description="Optional branch or tag ref")


@router.post(
    "/index",
    response_model=IndexingWorkflowResult,
    status_code=status.HTTP_200_OK,
    summary="Extract and index a GitHub repository",
)
def index_repository(payload: IndexRepositoryRequest) -> IndexingWorkflowResult:
    """Validates, downloads, chunks, embeds, and indexes a GitHub repository."""
    try:
        return run_indexing_workflow(raw_url=payload.url, ref=payload.ref)
    except InvalidRepositoryURLError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RepositoryNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RateLimitExceededError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except (
        RepositoryAccessError,
        RepositoryDownloadError,
        EmbeddingConfigurationError,
        EmbeddingAPIError,
        IndexingError,
        DatabaseError,
    ) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
