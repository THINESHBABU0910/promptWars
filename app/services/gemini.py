"""Gemini client with retry, failover, cache, and offline fallbacks."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.repos import get_cached_response, set_cached_response
from app.security import redact_pii

logger = logging.getLogger("steadyon.gemini")


def load_fallbacks() -> dict[str, Any]:
    path = Path(get_settings().fallbacks_path)
    return json.loads(path.read_text(encoding="utf-8"))


def cache_key(*parts: str) -> str:
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _extract_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if text:
        return text.strip()
    # google-genai responses may expose candidates
    try:
        candidates = response.candidates or []
        for cand in candidates:
            parts = cand.content.parts or []
            chunks = [getattr(p, "text", "") for p in parts if getattr(p, "text", None)]
            if chunks:
                return "\n".join(chunks).strip()
    except Exception:
        pass
    return ""


def parse_json_loose(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                data = json.loads(cleaned[start : end + 1])
                return data if isinstance(data, dict) else None
            except json.JSONDecodeError:
                return None
    return None


class GeminiService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None
        if self.settings.gemini_api_key:
            try:
                from google import genai

                self._client = genai.Client(api_key=self.settings.gemini_api_key)
            except Exception as exc:  # pragma: no cover - import/env edge
                logger.warning("Gemini client init failed: %s", exc)
                self._client = None

    @property
    def configured(self) -> bool:
        return self._client is not None

    async def generate_text(
        self,
        prompt: str,
        *,
        cache_namespace: str,
        temperature: float = 0.4,
        use_cache: bool = True,
    ) -> tuple[str, str]:
        """Return (text, source) where source is gemini|fallback."""
        safe_prompt = redact_pii(prompt)
        key = cache_key(cache_namespace, safe_prompt)
        if use_cache:
            cached = get_cached_response(key)
            if cached and "text" in cached:
                return cached["text"], cached.get("source", "gemini")

        if not self._client:
            return "", "fallback"

        models = [
            self.settings.gemini_primary_model,
            self.settings.gemini_failover_model,
        ]
        last_error: Exception | None = None
        for model in models:
            try:
                text = await asyncio.wait_for(
                    asyncio.to_thread(self._sync_generate, model, safe_prompt, temperature),
                    timeout=self.settings.gemini_timeout_seconds,
                )
                if text:
                    set_cached_response(key, {"text": text, "source": "gemini"})
                    return text, "gemini"
            except Exception as exc:
                last_error = exc
                logger.warning("Gemini model %s failed: %s", model, exc)
                continue
        if last_error:
            logger.warning("All Gemini models failed: %s", last_error)
        return "", "fallback"

    def _sync_generate(self, model: str, prompt: str, temperature: float) -> str:
        from google.genai import types

        response = self._client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=512,
            ),
        )
        return _extract_text(response)

    async def generate_multimodal(
        self,
        prompt: str,
        *,
        image_bytes: bytes,
        mime_type: str,
        cache_namespace: str = "scan",
    ) -> tuple[str, str]:
        safe_prompt = redact_pii(prompt)
        # Do not cache raw image bytes; cache is optional skip for multimodal
        if not self._client:
            return "", "fallback"

        models = [
            self.settings.gemini_primary_model,
            self.settings.gemini_failover_model,
        ]
        for model in models:
            try:
                text = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._sync_multimodal,
                        model,
                        safe_prompt,
                        image_bytes,
                        mime_type,
                    ),
                    timeout=self.settings.gemini_timeout_seconds,
                )
                if text:
                    return text, "gemini"
            except Exception as exc:
                logger.warning("Gemini multimodal %s failed: %s", model, exc)
                continue
        return "", "fallback"

    def _sync_multimodal(
        self,
        model: str,
        prompt: str,
        image_bytes: bytes,
        mime_type: str,
    ) -> str:
        from google.genai import types

        response = self._client.models.generate_content(
            model=model,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(text=prompt),
                        types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                    ],
                )
            ],
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=512,
            ),
        )
        return _extract_text(response)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not self._client or not texts:
            return [[] for _ in texts]
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._sync_embed, texts),
                timeout=self.settings.gemini_timeout_seconds * 2,
            )
        except Exception as exc:
            logger.warning("Embedding failed: %s", exc)
            return [[] for _ in texts]

    def _sync_embed(self, texts: list[str]) -> list[list[float]]:
        from google.genai import types

        result: list[list[float]] = []
        for text in texts:
            response = self._client.models.embed_content(
                model=self.settings.gemini_embedding_model,
                contents=redact_pii(text),
                config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
            )
            values = []
            if getattr(response, "embeddings", None):
                values = list(response.embeddings[0].values)
            elif getattr(response, "embedding", None):
                values = list(response.embedding.values)
            result.append(values)
        return result


_service: GeminiService | None = None


def get_gemini() -> GeminiService:
    global _service
    if _service is None:
        _service = GeminiService()
    return _service


def reset_gemini_for_tests() -> None:
    global _service
    _service = None
