"""Gemini provider — one instance per API key."""

from __future__ import annotations

import asyncio
import logging
from typing import TypeVar

from pydantic import BaseModel

from app.config import get_settings

logger = logging.getLogger("steadyon.providers.gemini")
T = TypeVar("T", bound=BaseModel)


class GeminiProvider:
    def __init__(self, api_key: str, *, name: str = "gemini") -> None:
        self.name = name
        self.supports_vision = True
        self.supports_embeddings = True
        self._settings = get_settings()
        self._client = None
        if api_key:
            try:
                from google import genai

                self._client = genai.Client(api_key=api_key)
            except Exception as exc:  # pragma: no cover
                logger.warning("Gemini client init failed (%s): %s", name, exc)
                self._client = None

    @property
    def configured(self) -> bool:
        return self._client is not None

    async def complete_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        temperature: float = 0.3,
    ) -> T | None:
        if not self._client:
            return None
        for model in (self._settings.gemini_primary_model, self._settings.gemini_failover_model):
            try:
                parsed = await asyncio.wait_for(
                    asyncio.to_thread(self._sync_structured, model, prompt, schema, temperature),
                    timeout=self._settings.gemini_timeout_seconds,
                )
                if parsed is not None:
                    return parsed
            except Exception as exc:
                logger.warning(
                    "%s structured %s failed: %s: %s", self.name, model, type(exc).__name__, exc
                )
        return None

    def _sync_structured(
        self,
        model: str,
        prompt: str,
        schema: type[T],
        temperature: float,
    ) -> T | None:
        from google.genai import types

        response = self._client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=512,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        return self._coerce(response, schema)

    async def complete_vision(
        self,
        prompt: str,
        schema: type[T],
        *,
        image_bytes: bytes,
        mime_type: str,
        temperature: float = 0.2,
    ) -> T | None:
        if not self._client:
            return None
        for model in (self._settings.gemini_primary_model, self._settings.gemini_failover_model):
            try:
                parsed = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._sync_multimodal,
                        model,
                        prompt,
                        schema,
                        image_bytes,
                        mime_type,
                        temperature,
                    ),
                    timeout=self._settings.gemini_timeout_seconds,
                )
                if parsed is not None:
                    return parsed
            except Exception as exc:
                logger.warning(
                    "%s vision %s failed: %s: %s", self.name, model, type(exc).__name__, exc
                )
        return None

    def _sync_multimodal(
        self,
        model: str,
        prompt: str,
        schema: type[T],
        image_bytes: bytes,
        mime_type: str,
        temperature: float,
    ) -> T | None:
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
                temperature=temperature,
                max_output_tokens=512,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        return self._coerce(response, schema)

    async def complete_audio_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        audio_bytes: bytes,
        mime_type: str,
    ) -> T | None:
        if not self._client:
            return None
        for model in (self._settings.gemini_primary_model, self._settings.gemini_failover_model):
            try:
                parsed = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._sync_audio,
                        model,
                        prompt,
                        schema,
                        audio_bytes,
                        mime_type,
                    ),
                    timeout=self._settings.gemini_timeout_seconds,
                )
                if parsed is not None:
                    return parsed
            except Exception as exc:
                logger.warning(
                    "%s audio %s failed: %s: %s", self.name, model, type(exc).__name__, exc
                )
        return None

    def _sync_audio(
        self,
        model: str,
        prompt: str,
        schema: type[T],
        audio_bytes: bytes,
        mime_type: str,
    ) -> T | None:
        from google.genai import types

        response = self._client.models.generate_content(
            model=model,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(text=prompt),
                        types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                    ],
                )
            ],
            config=types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=256,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        return self._coerce(response, schema)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not self._client or not texts:
            return [[] for _ in texts]
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._sync_embed, texts),
                timeout=self._settings.gemini_timeout_seconds * 2,
            )
        except Exception as exc:
            logger.warning("%s embed failed: %s: %s", self.name, type(exc).__name__, exc)
            return [[] for _ in texts]

    def _sync_embed(self, texts: list[str]) -> list[list[float]]:
        from google.genai import types

        batch_size = 100
        result: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = self._client.models.embed_content(
                model=self._settings.gemini_embedding_model,
                contents=batch,
                config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
            )
            embeddings = getattr(response, "embeddings", None) or []
            if len(embeddings) != len(batch):
                raise RuntimeError(
                    f"Embedding batch size mismatch: got {len(embeddings)} for {len(batch)} texts"
                )
            for emb in embeddings:
                result.append(list(emb.values))
        return result

    async def synthesize_speech(self, text: str) -> bytes | None:
        if not self._client or not text:
            return None
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._sync_tts, text),
                timeout=self._settings.tts_timeout_seconds,
            )
        except Exception as exc:
            logger.warning("%s TTS failed: %s: %s", self.name, type(exc).__name__, exc)
            return None

    def _sync_tts(self, text: str) -> bytes | None:
        import base64
        import struct

        from google.genai import types

        response = self._client.models.generate_content(
            model=self._settings.gemini_tts_model,
            contents=text,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
                    )
                ),
            ),
        )
        try:
            for cand in response.candidates or []:
                for part in cand.content.parts or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        data = inline.data
                        if isinstance(data, str):
                            data = base64.b64decode(data)
                        sample_rate = 24000
                        channels = 1
                        byte_rate = sample_rate * channels * 2
                        data_size = len(data)
                        header = struct.pack(
                            "<4sI4s4sIHHIIHH4sI",
                            b"RIFF",
                            36 + data_size,
                            b"WAVE",
                            b"fmt ",
                            16,
                            1,
                            channels,
                            sample_rate,
                            byte_rate,
                            channels * 2,
                            16,
                            b"data",
                            data_size,
                        )
                        return header + data
        except Exception as exc:
            logger.warning("%s TTS parse failed: %s: %s", self.name, type(exc).__name__, exc)
        return None

    @staticmethod
    def _coerce(response: object, schema: type[T]) -> T | None:
        parsed = getattr(response, "parsed", None)
        if parsed is None:
            return None
        if isinstance(parsed, schema):
            return parsed
        try:
            return schema.model_validate(parsed)
        except Exception:
            return None
