"""
RAG Answer Generator Service
============================
Provides LLM generation services via Groq models.
Prompt definitions, templates, and citation instructions are directly imported from instructions.py.
"""

import logging
import time
from typing import Iterator, List, Optional

from app.core.config import settings
from app.core.exceptions.retrieval import GenerationAPIError
from app.integrations.groq.client import GroqClient, groq_client
from app.models.retrieval import RAGResponse, SearchResult
from app.utils.prompt_builder import GENERATION_FAILURE, INSUFFICIENT_CONTEXT, SYSTEM_INSTRUCTION, build_prompt

logger = logging.getLogger(__name__)


class GenerationService:
    """
    Manages Groq LLM generation, API execution with retries, and token streaming.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        fallback_models: Optional[List[str]] = None,
        temperature: float = 0.2,
        client: Optional[GroqClient] = None,
    ):
        self.groq = client or (GroqClient(api_key=api_key) if api_key else groq_client)
        self.model = model or settings.groq_generation_model
        fallbacks = settings.groq_fallback_models if fallback_models is None else fallback_models
        self.models: List[str] = list(dict.fromkeys(m for m in [self.model, *fallbacks] if m))
        self.last_model_used: str = self.model
        self.temperature = temperature

    @property
    def api_key(self) -> Optional[str]:
        return self.groq.api_key

    @api_key.setter
    def api_key(self, value: Optional[str]) -> None:
        self.groq.api_key = value

    def get_client(self):
        return self.groq.get_client()

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        if isinstance(exc, GenerationAPIError):
            return exc.retryable
        return True

    @staticmethod
    def _is_rate_limited(exc: Exception) -> bool:
        if isinstance(exc, GenerationAPIError) and exc.status_code == 429:
            return True
        return any(term in str(exc).lower() for term in ("429", "resource_exhausted", "quota", "rate_limit"))

    def _call_api_with_retry(self, prompt: str, max_retries: int = 2) -> str:
        if not prompt.strip():
            return INSUFFICIENT_CONTEXT

        last_exc: Optional[Exception] = None
        for model_idx, model_name in enumerate(self.models):
            has_fallback = model_idx < len(self.models) - 1
            delay = 1.0

            for attempt in range(max_retries):
                try:
                    response_text = self.groq.generate_content(
                        model=model_name,
                        contents=prompt,
                        system_instruction=SYSTEM_INSTRUCTION,
                        temperature=self.temperature,
                    )
                    self.last_model_used = model_name
                    text = (response_text or "").strip()
                    return text or INSUFFICIENT_CONTEXT
                except Exception as exc:
                    last_exc = exc
                    rate_limited = self._is_rate_limited(exc)
                    retryable = self._is_retryable_error(exc)
                    logger.warning(
                        "Groq generation attempt failed",
                        extra={
                            "stage": "generate",
                            "model": model_name,
                            "attempt": attempt + 1,
                            "max_retries": max_retries,
                            "rate_limited": rate_limited,
                            "retryable": retryable,
                            "error": str(exc),
                        },
                    )
                    if not retryable:
                        raise exc if isinstance(exc, GenerationAPIError) else GenerationAPIError(
                            f"Generation API failed: {exc}", retryable=False
                        ) from exc
                    if rate_limited and has_fallback:
                        break
                    if attempt < max_retries - 1:
                        time.sleep(delay if rate_limited else 1.0)
                        if rate_limited:
                            delay *= 2.0

        raise GenerationAPIError(
            f"Generation API failed across models {self.models}: {last_exc}"
        ) from last_exc

    def generate(
        self,
        query: str,
        context_chunks: List[SearchResult],
    ) -> str:
        """
        Generates a grounded technical answer for a given user query and context chunks.
        """
        if not query or not query.strip():
            return INSUFFICIENT_CONTEXT

        if not context_chunks:
            return INSUFFICIENT_CONTEXT

        prompt = build_prompt(query=query, context_chunks=context_chunks)
        logger.info(
            "Prompt built",
            extra={
                "stage": "prompt",
                "model": self.model,
                "chunk_count": len(context_chunks),
                "prompt_chars": len(prompt),
                "has_api_key": bool(self.api_key),
            },
        )

        try:
            answer = self._call_api_with_retry(prompt)
            logger.info(
                "Generation completed",
                extra={"stage": "generate", "model": self.model, "answer_chars": len(answer)},
            )
            return answer
        except GenerationAPIError:
            logger.exception(
                "Generation failed; returning fallback",
                extra={"stage": "generate", "model": self.model},
            )
            return GENERATION_FAILURE

    def generate_stream(
        self,
        query: str,
        context_chunks: List[SearchResult],
    ) -> Iterator[str]:
        """
        Streams generated answer tokens in real-time for chat interfaces.
        """
        if not query or not query.strip() or not context_chunks:
            yield INSUFFICIENT_CONTEXT
            return

        prompt = build_prompt(query=query, context_chunks=context_chunks)
        logger.info(
            "Prompt built for stream",
            extra={
                "stage": "prompt",
                "model": self.model,
                "chunk_count": len(context_chunks),
                "prompt_chars": len(prompt),
                "has_api_key": bool(self.api_key),
            },
        )

        total_chars = 0
        last_exc: Optional[Exception] = None
        for model_idx, model_name in enumerate(self.models):
            emitted = False
            try:
                response_stream = self.groq.generate_content_stream(
                    model=model_name,
                    contents=prompt,
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=self.temperature,
                )
                for chunk_text in response_stream:
                    if chunk_text:
                        if not emitted:
                            self.last_model_used = model_name
                            emitted = True
                        total_chars += len(chunk_text)
                        yield chunk_text
                self.last_model_used = model_name
                logger.info(
                    "Streaming generation completed",
                    extra={"stage": "generate_stream", "model": model_name, "answer_chars": total_chars},
                )
                return
            except Exception as exc:
                last_exc = exc
                retryable = self._is_retryable_error(exc)
                has_fallback = model_idx < len(self.models) - 1
                if not emitted and retryable and has_fallback:
                    logger.warning(
                        "Streaming generation failed; trying fallback model",
                        extra={
                            "stage": "generate_stream",
                            "model": model_name,
                            "next_model": self.models[model_idx + 1],
                            "error": str(exc),
                        },
                    )
                    continue
                logger.exception(
                    "Streaming generation failed",
                    extra={"stage": "generate_stream", "model": model_name},
                )
                if isinstance(exc, GenerationAPIError):
                    raise
                raise GenerationAPIError(f"Streaming generation failed: {exc}") from exc

        raise GenerationAPIError(
            f"Streaming generation failed across models {self.models}: {last_exc}"
        ) from last_exc

    def generate_response(
        self,
        query: str,
        repo_id: str,
        context_chunks: List[SearchResult],
    ) -> RAGResponse:
        """
        Synthesizes an answer and returns a typed RAGResponse.
        """
        start_time = time.perf_counter()
        answer = self.generate(query=query, context_chunks=context_chunks)
        duration = round(time.perf_counter() - start_time, 3)

        return RAGResponse(
            answer=answer,
            repo_id=repo_id,
            query=query,
            citations=[],  # Populated downstream by citation_verifier
            sources=context_chunks,
            duration_seconds=duration,
        )


# Default singleton instance
generator = GenerationService()
