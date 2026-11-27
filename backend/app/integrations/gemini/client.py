"""
Gemini Integration Client
=========================
Encapsulates Google GenAI SDK initialization and embedding calls.
"""

import os
from typing import Any, List, Optional
from google import genai
from google.genai import types

from app.core.config import settings
from app.core.exceptions.embedding import EmbeddingConfigurationError


class GeminiClient:
    """Thin, injectable wrapper around google.genai.Client."""

    def __init__(self, api_key: Optional[str] = None):
        self._api_key = api_key or settings.gemini_api_key or os.getenv("GEMINI_API_KEY")
        self._client: Optional[genai.Client] = None

    @property
    def api_key(self) -> Optional[str]:
        return self._api_key

    @api_key.setter
    def api_key(self, value: Optional[str]) -> None:
        self._api_key = value
        self._client = None

    def get_client(self) -> genai.Client:
        if self._client is None:
            key = self._api_key or os.getenv("GEMINI_API_KEY")
            if not key:
                raise EmbeddingConfigurationError("GEMINI_API_KEY is not configured.")
            self._client = genai.Client(api_key=key)
        return self._client

    def embed_content(
        self,
        model: str,
        contents: List[str],
        task_type: str,
        output_dimensionality: int,
    ) -> Any:
        config = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=output_dimensionality,
        )
        return self.get_client().models.embed_content(
            model=model,
            contents=contents,
            config=config,
        )


gemini_client = GeminiClient()
