"""
API Router Registry
===================
Aggregates all HTTP route modules under the /api prefix.
"""

from fastapi import APIRouter

from app.api.routes import chat, indexing

api_router = APIRouter(prefix="/api")
api_router.include_router(indexing.router)
api_router.include_router(chat.router)


@api_router.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok"}
