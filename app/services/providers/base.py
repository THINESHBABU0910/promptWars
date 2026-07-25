"""Provider protocol for structured, vision, and embedding completions."""

from __future__ import annotations

from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class Provider(Protocol):
    name: str
    supports_vision: bool
    supports_embeddings: bool

    async def complete_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        temperature: float = 0.3,
    ) -> T | None: ...

    async def complete_vision(
        self,
        prompt: str,
        schema: type[T],
        *,
        image_bytes: bytes,
        mime_type: str,
        temperature: float = 0.2,
    ) -> T | None: ...

    async def embed(self, texts: list[str]) -> list[list[float]]: ...

    async def complete_audio_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        audio_bytes: bytes,
        mime_type: str,
    ) -> T | None: ...
