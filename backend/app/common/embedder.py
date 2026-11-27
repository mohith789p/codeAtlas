"""Unified Embedding Service: Gemini API embeddings, batching, caching, and L2 normalization."""

import hashlib
import math
import time
from typing import Dict, List, Optional

from app.core.config import settings
from app.core.exceptions.embedding import EmbeddingAPIError
from app.integrations.gemini.client import GeminiClient, gemini_client

class EmbeddingService:
    """Manages Gemini embedding generation, batching, retry logic, and caching."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        batch_size: Optional[int] = None,
        dimension: Optional[int] = None,
        max_cache_size: int = 10000,
        client: Optional[GeminiClient] = None,
    ):
        self.gemini = client or (GeminiClient(api_key=api_key) if api_key else gemini_client)
        self.model = model or settings.gemini_embedding_model
        self.batch_size = batch_size or settings.embedding_batch_size
        self.dimension = dimension or settings.embedding_dimension
        self.max_cache_size = max_cache_size
        self._cache: Dict[str, List[float]] = {}

    @property
    def api_key(self) -> Optional[str]:
        return self.gemini.api_key

    @api_key.setter
    def api_key(self, value: Optional[str]) -> None:
        self.gemini.api_key = value

    def get_client(self):
        return self.gemini.get_client()

    def zero_vector(self) -> List[float]:
        return [0.0] * self.dimension

    @staticmethod
    def _normalize_l2(vector: List[float]) -> List[float]:
        norm = math.hypot(*vector)
        return [x / norm for x in vector] if norm > 0.0 else vector

    def _call_api_with_retry(self, texts: List[str], task_type: str, max_retries: int = 4) -> List[List[float]]:
        if not texts:
            return []
        delay = 1.0
        for attempt in range(max_retries):
            try:
                res = self.gemini.embed_content(
                    model=self.model,
                    contents=texts,
                    task_type=task_type,
                    output_dimensionality=self.dimension,
                )
                if res.embeddings:
                    return [
                        self._normalize_l2(list(e.values)) if (e and e.values) else self.zero_vector()
                        for e in res.embeddings
                    ]
                return [self.zero_vector() for _ in texts]
            except Exception as e:
                is_rate_limit = any(t in str(e).lower() for t in ("429", "resource_exhausted", "quota"))
                if attempt == max_retries - 1:
                    raise EmbeddingAPIError(f"Embedding API failed after {max_retries} attempts: {e}") from e
                time.sleep(delay if is_rate_limit else 1.0)
                if is_rate_limit:
                    delay *= 2.0
        return [self.zero_vector() for _ in texts]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        results: List[Optional[List[float]]] = [None] * len(texts)
        missing_idx, missing_texts, missing_hashes = [], [], []
        for i, text in enumerate(texts):
            h = hashlib.sha256(f"{self.model}:{self.dimension}:{text}".encode()).hexdigest()
            if h in self._cache:
                results[i] = self._cache[h]
            else:
                missing_idx.append(i)
                missing_texts.append(text)
                missing_hashes.append(h)

        for start in range(0, len(missing_texts), self.batch_size):
            end = start + self.batch_size
            vectors = self._call_api_with_retry(missing_texts[start:end], task_type="RETRIEVAL_DOCUMENT")
            for idx, h, vec in zip(missing_idx[start:end], missing_hashes[start:end], vectors):
                results[idx] = vec
                if len(self._cache) < self.max_cache_size:
                    self._cache[h] = vec

        zero = self.zero_vector()
        return [vec if vec is not None else zero for vec in results]

    def embed_query(self, query: str) -> List[float]:
        cleaned = (query or "").strip()
        if not cleaned:
            return self.zero_vector()
        cache_key = hashlib.sha256(f"{self.model}:{self.dimension}:q:{cleaned}".encode()).hexdigest()
        if cache_key in self._cache:
            return self._cache[cache_key]
        vectors = self._call_api_with_retry([cleaned], task_type="CODE_RETRIEVAL_QUERY")
        vec = vectors[0] if vectors else self.zero_vector()
        if len(self._cache) < self.max_cache_size:
            self._cache[cache_key] = vec
        return vec

embedding_service = EmbeddingService()