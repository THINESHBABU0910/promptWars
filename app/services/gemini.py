"""Gemini/AI facade — thin adapter over the multi-provider chain."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from app.config import get_settings
from app.security import redact_pii
from app.services.cache import cache_key, get_cache, set_cache
from app.services.providers.chain import get_chain, reset_chain_for_tests

logger = logging.getLogger("steadyon.gemini")
T = TypeVar("T", bound=BaseModel)


def load_fallbacks() -> dict[str, Any]:
    path = Path(get_settings().fallbacks_path)
    return json.loads(path.read_text(encoding="utf-8"))


class GeminiService:
    """Backward-compatible facade used by *_svc modules."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._chain = get_chain()

    @property
    def configured(self) -> bool:
        return self._chain.configured

    async def generate_text(
        self,
        prompt: str,
        *,
        cache_namespace: str,
        temperature: float = 0.4,
        use_cache: bool = True,
    ) -> tuple[str, str]:
        from app.services.drafts import JourneyDraft

        # Reuse structured path for plain text via a minimal draft.
        class _TextDraft(BaseModel):
            text: str

        safe_prompt = redact_pii(prompt)
        key = cache_key(cache_namespace, safe_prompt)
        if use_cache:
            cached = get_cache(key)
            if cached and "text" in cached:
                return cached["text"], cached.get("source", "gemini")

        draft, source = await self._chain.generate_structured(
            safe_prompt + "\n\nProduce a short helpful response in field `text`.",
            _TextDraft,
            cache_namespace=cache_namespace,
            temperature=temperature,
            use_cache=False,
        )
        if draft and draft.text:
            set_cache(key, {"text": draft.text, "source": source})
            return draft.text, source
        # Fallback: try JourneyDraft-shaped reflection if callers expect free text
        _ = JourneyDraft
        return "", "fallback"

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        cache_namespace: str,
        temperature: float = 0.3,
        use_cache: bool = True,
    ) -> tuple[T | None, str]:
        return await self._chain.generate_structured(
            prompt,
            schema,
            cache_namespace=cache_namespace,
            temperature=temperature,
            use_cache=use_cache,
        )

    async def generate_multimodal_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        image_bytes: bytes,
        mime_type: str,
        temperature: float = 0.2,
    ) -> tuple[T | None, str]:
        return await self._chain.generate_multimodal_structured(
            prompt,
            schema,
            image_bytes=image_bytes,
            mime_type=mime_type,
            temperature=temperature,
        )

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        mime_type: str,
    ) -> tuple[str, str]:
        from app.services.drafts import TranscribeDraft

        prompt = (
            "Transcribe the spoken audio verbatim in the original language. "
            "Return only the spoken words. If silence or unintelligible, return an empty string."
        )
        draft, source = await self._chain.generate_audio_structured(
            prompt,
            TranscribeDraft,
            audio_bytes=audio_bytes,
            mime_type=mime_type,
        )
        if draft is not None:
            return draft.text.strip(), source
        return "", "fallback"

    async def synthesize_speech(self, text: str) -> bytes | None:
        return await self._chain.synthesize_speech(text)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return await self._chain.embed_texts(texts)


_service: GeminiService | None = None


def get_gemini() -> GeminiService:
    global _service
    if _service is None:
        _service = GeminiService()
    return _service


def reset_gemini_for_tests() -> None:
    global _service
    _service = None
    reset_chain_for_tests()
