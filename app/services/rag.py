"""Lightweight RAG over the curated educational corpus."""

from __future__ import annotations

import json
import logging
import math
import re
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.services.gemini import get_gemini

logger = logging.getLogger("steadyon.rag")


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", text.lower())}


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class KnowledgeBase:
    def __init__(self) -> None:
        self.passages: list[dict[str, Any]] = []
        self.embeddings: list[list[float]] = []
        self._ready = False

    def load(self) -> None:
        path = Path(get_settings().knowledge_path)
        self.passages = json.loads(path.read_text(encoding="utf-8"))
        self.embeddings = [[] for _ in self.passages]
        self._ready = True

    async def ensure_embeddings(self) -> None:
        if not self._ready:
            self.load()
        if any(self.embeddings):
            return
        gemini = get_gemini()
        if not gemini.configured:
            logger.info("Skipping corpus embeddings; Gemini not configured")
            return
        texts = [f"{p['title']}. {p['text']}" for p in self.passages]
        self.embeddings = await gemini.embed_texts(texts)

    def lexical_retrieve(self, question: str, k: int = 4) -> list[dict[str, Any]]:
        q = _tokenize(question)
        scored: list[tuple[float, dict[str, Any]]] = []
        for passage in self.passages:
            tokens = _tokenize(f"{passage['title']} {passage['topic']} {passage['text']}")
            overlap = len(q & tokens)
            if overlap:
                scored.append((float(overlap), passage))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [p for _, p in scored[:k]]

    async def retrieve(self, question: str, k: int = 4) -> list[dict[str, Any]]:
        if not self._ready:
            self.load()
        await self.ensure_embeddings()
        gemini = get_gemini()
        if gemini.configured and any(self.embeddings):
            vectors = await gemini.embed_texts([question])
            q_vec = vectors[0] if vectors else []
            if q_vec:
                scored = [
                    (_cosine(q_vec, emb), passage)
                    for emb, passage in zip(self.embeddings, self.passages)
                ]
                scored.sort(key=lambda item: item[0], reverse=True)
                top = [p for score, p in scored[:k] if score > 0.15]
                if top:
                    return top
        return self.lexical_retrieve(question, k=k)


_kb: KnowledgeBase | None = None


def get_kb() -> KnowledgeBase:
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
        _kb.load()
    return _kb


def reset_kb_for_tests() -> None:
    global _kb
    _kb = None
