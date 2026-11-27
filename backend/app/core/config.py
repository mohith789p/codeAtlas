"""
Application Configuration
=========================
Central configuration for CodeAtlas backend.
Values can be overridden via environment variables or .env file.
"""

from pathlib import Path
from typing import Dict, List, Set
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_title: str = "CodeAtlas API"
    app_version: str = "1.0.0"
    log_level: str = "INFO"
    log_file: Path = Path("logs/app.log")
    log_max_bytes: int = 10 * 1024 * 1024  # 10 MB
    log_backup_count: int = 5

    # Relational Database (PostgreSQL)
    database_url: str = ""
    db_pool_min_size: int = 1
    db_pool_max_size: int = 10

    # GitHub
    github_api_base: str = "https://api.github.com"
    user_agent: str = "CodeAtlas/1.0"
    accept_header: str = "application/vnd.github.v3+json"

    # Timeouts
    api_timeout: float = 30.0
    download_timeout: float = 60.0

    # Storage
    storage_root: Path = Path("storage/repos")
    lancedb_uri: Path = Path("storage/lancedb")
    table_name: str = "code_chunks"
    fts_index_column: str = "code_content"

    # Gemini (Embeddings)
    gemini_api_key: str = ""
    gemini_embedding_model: str = "models/text-embedding-004"
    embedding_dimension: int = 768
    embedding_batch_size: int = 64

    # Groq (Generation)
    groq_api_key: str = ""
    groq_api_base: str = "https://api.groq.com/openai/v1"
    groq_generation_model: str = "openai/gpt-oss-120b"
    groq_fallback_models: List[str] = ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"]

    # Chunking
    chunk_max_tokens: int = 400
    chunk_overlap_tokens: int = 40
    chars_per_token: float = 3.8

    # In-Flight Extraction Filters
    ignored_directories: Set[str] = {
        "node_modules", "dist", "build", "out", "target", "__pycache__",
        ".git", ".next", ".nuxt", ".venv", "venv",
    }
    ignored_extensions: Set[str] = {
        ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".webp",
        ".mp4", ".mov", ".avi", ".mp3", ".wav",
        ".zip", ".tar", ".gz", ".7z", ".rar",
        ".exe", ".dll", ".so", ".dylib", ".class", ".pyc", ".wasm", ".pdf",
    }
    max_file_size_bytes: int = 5 * 1024 * 1024

    # Retrieval & Generation Fallbacks
    fallback_insufficient_context: str = (
        "I couldn't find enough relevant information in the codebase to answer your question."
    )
    fallback_generation_failure: str = (
        "I'm unable to generate an answer right now. Please try again."
    )

    @property
    def default_headers(self) -> Dict[str, str]:
        return {
            "Accept": self.accept_header,
            "User-Agent": self.user_agent,
        }


settings = Settings()
