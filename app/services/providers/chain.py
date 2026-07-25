"""Ordered failover chain with per-provider circuit breaker."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TypeVar

from pydantic import BaseModel

from app.config import get_settings
from app.security import redact_pii
from app.services.cache import cache_key, get_cache, memory_cache, set_cache
from app.services.providers.gemini_provider import GeminiProvider
from app.services.providers.openai_compat import OpenAICompatProvider

logger = logging.getLogger("steadyon.providers.chain")
T = TypeVar("T", bound=BaseModel)

# A 429 means the whole key is throttled, so back off far longer than a
# one-off error — this is what keeps a live demo from stalling.
RATE_LIMIT_MULTIPLIER = 5
RATE_LIMIT_MARKERS = ("429", "rate limit", "quota", "resource_exhausted", "too many requests")

TRANSIENT_RETRIES = 1
RETRY_BACKOFF_SECONDS = 0.4


def _is_rate_limited(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    return any(marker in text for marker in RATE_LIMIT_MARKERS)


def _source_name(provider_name: str) -> str:
    """Collapse per-model links ('sify:gpt-4o-mini') to a stable UI badge."""
    if provider_name.startswith("gemini"):
        return "gemini"
    return provider_name.split(":", 1)[0]


class ProviderChain:
    def __init__(self) -> None:
        settings = get_settings()
        self._providers: list[AnyProvider] = []
        self._failures: dict[str, float] = {}

        key1 = (settings.gemini_api_key or "").strip()
        key2 = (settings.gemini_api_key_2 or "").strip()
        if key1:
            self._providers.append(GeminiProvider(key1, name="gemini-1"))
        if key2 and key2 != key1:
            self._providers.append(GeminiProvider(key2, name="gemini-2"))

        # Every configured free model becomes its own link in the chain, so a
        # single throttled model never takes the whole provider offline.
        sify_key = (settings.sify_api_key or "").strip()
        if sify_key:
            for idx, model in enumerate(settings.sify_models):
                self._providers.append(
                    OpenAICompatProvider(
                        name="sify" if idx == 0 else f"sify:{model}",
                        api_key=sify_key,
                        base_url=settings.sify_base_url,
                        model=model,
                        embedding_model=settings.sify_embedding_model if idx == 0 else None,
                        supports_vision=idx == 0,
                    )
                )
        ollama_key = (settings.ollama_api_key or "").strip()
        if ollama_key:
            for idx, model in enumerate(settings.ollama_models):
                self._providers.append(
                    OpenAICompatProvider(
                        name="ollama" if idx == 0 else f"ollama:{model}",
                        api_key=ollama_key,
                        base_url=settings.ollama_base_url,
                        model=model,
                        embedding_model=None,
                        supports_vision=False,
                    )
                )

    @property
    def configured(self) -> bool:
        return any(getattr(p, "configured", False) for p in self._providers)

    @property
    def provider_names(self) -> list[str]:
        return [p.name for p in self._providers if getattr(p, "configured", False)]

    def _available(
        self,
        *,
        vision: bool = False,
        audio: bool = False,
        embedding: bool = False,
    ) -> list[AnyProvider]:
        now = time.monotonic()
        out: list[AnyProvider] = []
        for p in self._providers:
            if not getattr(p, "configured", False):
                continue
            until = self._failures.get(p.name, 0.0)
            if until and now < until:
                continue
            if vision and not getattr(p, "supports_vision", False):
                continue
            if audio and not isinstance(p, GeminiProvider):
                continue
            # Skip links with no embedding model rather than burning a failure.
            if embedding and not p.supports_embeddings:
                continue
            out.append(p)
        return out

    def _trip(self, name: str, exc: Exception | None = None) -> None:
        base = get_settings().circuit_breaker_seconds
        cooldown = base * RATE_LIMIT_MULTIPLIER if exc and _is_rate_limited(exc) else base
        self._failures[name] = time.monotonic() + cooldown
        logger.warning("Circuit open for %s (%.0fs)", name, cooldown)

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        cache_namespace: str,
        temperature: float = 0.3,
        use_cache: bool = True,
    ) -> tuple[T | None, str]:
        safe_prompt = redact_pii(prompt)
        key = cache_key(cache_namespace, safe_prompt, schema.__name__)
        if use_cache:
            cached = get_cache(key)
            if cached and "data" in cached:
                try:
                    return schema.model_validate(cached["data"]), cached.get("source", "gemini")
                except Exception:
                    pass

        for provider in self._available():
            parsed = await self._try_structured(provider, safe_prompt, schema, temperature)
            if parsed is not None:
                source = _source_name(provider.name)
                set_cache(key, {"data": parsed.model_dump(), "source": source})
                return parsed, source
        return None, "fallback"

    async def _try_structured(
        self,
        provider: AnyProvider,
        prompt: str,
        schema: type[T],
        temperature: float,
    ) -> T | None:
        """One retry for transient faults; rate limits skip straight to the
        next provider because retrying a throttled key only wastes time."""
        for attempt in range(TRANSIENT_RETRIES + 1):
            try:
                return await provider.complete_structured(prompt, schema, temperature=temperature)
            except Exception as exc:
                rate_limited = _is_rate_limited(exc)
                last_attempt = attempt == TRANSIENT_RETRIES
                logger.warning(
                    "%s failed (attempt %d): %s: %s",
                    provider.name,
                    attempt + 1,
                    type(exc).__name__,
                    exc,
                )
                if rate_limited or last_attempt:
                    self._trip(provider.name, exc)
                    return None
                await asyncio.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
        return None

    async def generate_multimodal_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        image_bytes: bytes,
        mime_type: str,
        temperature: float = 0.2,
    ) -> tuple[T | None, str]:
        safe_prompt = redact_pii(prompt)
        for provider in self._available(vision=True):
            try:
                parsed = await provider.complete_vision(
                    safe_prompt,
                    schema,
                    image_bytes=image_bytes,
                    mime_type=mime_type,
                    temperature=temperature,
                )
                if parsed is not None:
                    source = _source_name(provider.name)
                    return parsed, source
            except Exception as exc:
                logger.warning("%s vision failed: %s: %s", provider.name, type(exc).__name__, exc)
                self._trip(provider.name, exc)
        return None, "fallback"

    async def generate_audio_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        audio_bytes: bytes,
        mime_type: str,
    ) -> tuple[T | None, str]:
        safe_prompt = redact_pii(prompt)
        for provider in self._available(audio=True):
            try:
                parsed = await provider.complete_audio_structured(
                    safe_prompt,
                    schema,
                    audio_bytes=audio_bytes,
                    mime_type=mime_type,
                )
                if parsed is not None:
                    source = _source_name(provider.name)
                    return parsed, source
            except Exception as exc:
                logger.warning("%s audio failed: %s: %s", provider.name, type(exc).__name__, exc)
                self._trip(provider.name, exc)
        return None, "fallback"

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embeddings are quota-heavy, so results are cached and any provider
        may serve them. Returning empty vectors is safe: RAG falls back to
        lexical retrieval, so Learn keeps working either way."""
        if not texts:
            return []
        cleaned = [redact_pii(t) for t in texts]

        keys = [cache_key("embed", t) for t in cleaned]
        cached = [memory_cache.get(k) for k in keys]
        missing = [i for i, vec in enumerate(cached) if vec is None]
        if not missing:
            return [list(vec) for vec in cached]

        for provider in self._available(embedding=True):
            try:
                vectors = await provider.embed([cleaned[i] for i in missing])
            except Exception as exc:
                logger.warning("%s embed failed: %s: %s", provider.name, type(exc).__name__, exc)
                self._trip(provider.name, exc)
                continue
            if not vectors or not any(vectors):
                continue
            ttl = get_settings().cache_ttl_seconds
            for slot, vector in zip(missing, vectors, strict=False):
                if vector:
                    cached[slot] = vector
                    memory_cache.set(keys[slot], vector, ttl)
            if all(vec is not None for vec in cached):
                break

        return [list(vec) if vec else [] for vec in cached]

    async def synthesize_speech(self, text: str) -> bytes | None:
        safe = redact_pii(text)
        for provider in self._available(audio=True):
            try:
                wav = await provider.synthesize_speech(safe)
                if wav:
                    return wav
            except Exception as exc:
                logger.warning("%s TTS failed: %s: %s", provider.name, type(exc).__name__, exc)
                self._trip(provider.name, exc)
        return None


# Union of concrete providers used in the chain.
AnyProvider = GeminiProvider | OpenAICompatProvider

_chain: ProviderChain | None = None


def get_chain() -> ProviderChain:
    global _chain
    if _chain is None:
        _chain = ProviderChain()
    return _chain


def reset_chain_for_tests() -> None:
    global _chain
    _chain = None
