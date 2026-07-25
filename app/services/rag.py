"""Lightweight RAG over the curated educational corpus."""

from __future__ import annotations

import hashlib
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
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _corpus_fingerprint(passages: list[dict[str, Any]], model: str) -> str:
    h = hashlib.sha256()
    h.update(model.encode("utf-8"))
    for p in passages:
        h.update(b"\0")
        h.update(str(p.get("id", "")).encode("utf-8"))
        h.update(b"\0")
        h.update(str(p.get("title", "")).encode("utf-8"))
        h.update(b"\0")
        h.update(str(p.get("text", "")).encode("utf-8"))
    return h.hexdigest()


def _embeddings_cache_path() -> Path:
    """Store next to the SQLite DB (gitignored /data, or /tmp on Vercel)."""
    return Path(get_settings().database_path).resolve().parent / "embeddings_cache.json"


class KnowledgeBase:
    def __init__(self) -> None:
        self.passages: list[dict[str, Any]] = []
        self.embeddings: list[list[float]] = []
        self._ready = False
        self._fingerprint: str = ""

    def load(self) -> None:
        path = Path(get_settings().knowledge_path)
        self.passages = json.loads(path.read_text(encoding="utf-8"))
        self.embeddings = [[] for _ in self.passages]
        self._fingerprint = _corpus_fingerprint(
            self.passages, get_settings().gemini_embedding_model
        )
        self._ready = True
        self._load_cache()

    def _load_cache(self) -> bool:
        cache_path = _embeddings_cache_path()
        if not cache_path.is_file():
            return False
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Embeddings cache unreadable: %s", exc)
            return False
        if payload.get("fingerprint") != self._fingerprint:
            logger.info("Embeddings cache stale; will recompute")
            return False
        embeddings = payload.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(self.passages):
            logger.warning("Embeddings cache size mismatch; ignoring")
            return False
        if not all(isinstance(row, list) and row for row in embeddings):
            logger.warning("Embeddings cache incomplete; ignoring")
            return False
        self.embeddings = embeddings
        logger.info(
            "Loaded %d corpus embeddings from cache (%s)",
            len(embeddings),
            cache_path.name,
        )
        return True

    def _save_cache(self) -> None:
        if not any(self.embeddings):
            return
        cache_path = _embeddings_cache_path()
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "version": 1,
                "model": get_settings().gemini_embedding_model,
                "fingerprint": self._fingerprint,
                "embeddings": self.embeddings,
            }
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            tmp.replace(cache_path)
            logger.info("Saved corpus embeddings cache to %s", cache_path)
        except OSError as exc:
            logger.warning("Could not save embeddings cache: %s", exc)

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
        logger.info("Computing embeddings for %d corpus passages (one batched call)", len(texts))
        self.embeddings = await gemini.embed_texts(texts)
        if any(self.embeddings):
            self._save_cache()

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
                    for emb, passage in zip(self.embeddings, self.passages, strict=True)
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
