"""
Groq Integration Client
=======================
Encapsulates OpenAI-compatible HTTP calls to Groq for non-streaming and SSE streaming generation.
"""

import json
import os
from typing import Dict, Iterator, Optional
import httpx

from app.core.config import settings
from app.core.exceptions.retrieval import GenerationAPIError


class GroqClient:
    """Thin, injectable HTTP client for Groq chat completions."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        self._api_key = api_key or settings.groq_api_key or os.getenv("GROQ_API_KEY")
        self.base_url = (base_url or settings.groq_api_base).rstrip("/")
        self.timeout = timeout or settings.api_timeout

    @property
    def api_key(self) -> Optional[str]:
        return self._api_key

    @api_key.setter
    def api_key(self, value: Optional[str]) -> None:
        self._api_key = value

    def _require_key(self) -> str:
        key = self._api_key or os.getenv("GROQ_API_KEY")
        if not key:
            raise GenerationAPIError("GROQ_API_KEY is not configured.")
        return key

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._require_key()}",
            "Content-Type": "application/json",
        }

    def get_client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout)

    @staticmethod
    def _raise_for_http_error(exc: httpx.HTTPStatusError) -> None:
        code = exc.response.status_code
        retryable = code == 429 or code >= 500
        raise GenerationAPIError(
            f"Groq API HTTP {code}: {exc.response.text[:300]}",
            status_code=code,
            retryable=retryable,
        ) from exc

    def generate_content(
        self,
        model: str,
        contents: str,
        system_instruction: str,
        temperature: float = 0.2,
    ) -> str:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": contents},
            ],
            "temperature": temperature,
            "stream": False,
        }
        try:
            with self.get_client() as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            self._raise_for_http_error(exc)
        except httpx.RequestError as exc:
            raise GenerationAPIError(f"Groq request failed: {exc}", retryable=True) from exc

        choices = data.get("choices") or []
        if not choices:
            return ""
        return (choices[0].get("message") or {}).get("content") or ""

    def generate_content_stream(
        self,
        model: str,
        contents: str,
        system_instruction: str,
        temperature: float = 0.2,
    ) -> Iterator[str]:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": contents},
            ],
            "temperature": temperature,
            "stream": True,
        }
        try:
            with self.get_client() as client:
                with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if data_str == "[DONE]":
                            break
                        chunk = json.loads(data_str)
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        delta = choices[0].get("delta") or {}
                        text = delta.get("content")
                        if text:
                            yield text
        except httpx.HTTPStatusError as exc:
            self._raise_for_http_error(exc)
        except httpx.RequestError as exc:
            raise GenerationAPIError(f"Groq stream request failed: {exc}", retryable=True) from exc


groq_client = GroqClient()
