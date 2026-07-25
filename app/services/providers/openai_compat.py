"""OpenAI-compatible provider for Sify and Ollama Cloud."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, TypeVar

from pydantic import BaseModel

from app.config import get_settings

logger = logging.getLogger("steadyon.providers.openai")
T = TypeVar("T", bound=BaseModel)


class OpenAICompatProvider:
    def __init__(
        self,
        *,
        name: str,
        api_key: str,
        base_url: str,
        model: str,
        embedding_model: str | None = None,
        supports_vision: bool = False,
    ) -> None:
        self.name = name
        self.supports_vision = supports_vision
        self.supports_embeddings = bool(embedding_model)
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._embedding_model = embedding_model
        self._settings = get_settings()
        self._client = None
        if api_key and base_url:
            try:
                from openai import OpenAI

                self._client = OpenAI(api_key=api_key, base_url=self._base_url)
            except Exception as exc:  # pragma: no cover
                logger.warning("%s client init failed: %s", name, exc)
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
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._sync_structured, prompt, schema, temperature),
                timeout=self._settings.gemini_timeout_seconds,
            )
        except Exception as exc:
            logger.warning("%s structured failed: %s: %s", self.name, type(exc).__name__, exc)
            return None

    def _sync_structured(self, prompt: str, schema: type[T], temperature: float) -> T | None:
        schema_hint = json.dumps(schema.model_json_schema(), ensure_ascii=True)
        system = (
            "Return ONLY valid JSON matching this JSON Schema. "
            "No markdown fences, no commentary.\n"
            f"{schema_hint}"
        )
        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": 512,
        }
        # Prefer json_object; some gateways reject json_schema.
        try:
            kwargs["response_format"] = {"type": "json_object"}
            response = self._client.chat.completions.create(**kwargs)
        except Exception:
            kwargs.pop("response_format", None)
            response = self._client.chat.completions.create(**kwargs)
        content = (response.choices[0].message.content or "").strip()
        if not content:
            return None
        if content.startswith("```"):
            content = content.strip("`")
            if content.lower().startswith("json"):
                content = content[4:].strip()
        try:
            data = json.loads(content)
            return schema.model_validate(data)
        except Exception:
            return None

    async def complete_vision(
        self,
        prompt: str,
        schema: type[T],
        *,
        image_bytes: bytes,
        mime_type: str,
        temperature: float = 0.2,
    ) -> T | None:
        if not self._client or not self.supports_vision:
            return None
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(
                    self._sync_vision,
                    prompt,
                    schema,
                    image_bytes,
                    mime_type,
                    temperature,
                ),
                timeout=self._settings.gemini_timeout_seconds,
            )
        except Exception as exc:
            logger.warning("%s vision failed: %s: %s", self.name, type(exc).__name__, exc)
            return None

    def _sync_vision(
        self,
        prompt: str,
        schema: type[T],
        image_bytes: bytes,
        mime_type: str,
        temperature: float,
    ) -> T | None:
        import base64

        schema_hint = json.dumps(schema.model_json_schema(), ensure_ascii=True)
        b64 = base64.b64encode(image_bytes).decode("ascii")
        data_url = f"data:{mime_type};base64,{b64}"
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Return ONLY valid JSON matching this JSON Schema.\n" + schema_hint
                    ),
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
            temperature=temperature,
            max_tokens=512,
            response_format={"type": "json_object"},
        )
        content = (response.choices[0].message.content or "").strip()
        if not content:
            return None
        try:
            return schema.model_validate(json.loads(content))
        except Exception:
            return None

    async def complete_audio_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        audio_bytes: bytes,
        mime_type: str,
    ) -> T | None:
        # OpenAI-compat gateways here do not guarantee audio input — skip.
        return None

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not self._client or not self._embedding_model or not texts:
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
        response = self._client.embeddings.create(model=self._embedding_model, input=texts)
        by_index = {item.index: item.embedding for item in response.data}
        return [list(by_index[i]) for i in range(len(texts))]
