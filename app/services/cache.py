"""Two-layer cache: in-process TTL (hot) and SQLite (durable)."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from app.config import get_settings
from app.repos import get_cached_response, purge_expired_cache, set_cached_response


def cache_key(*parts: str) -> str:
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class TTLCache:
    """Small in-process cache so repeated demo actions never re-hit an API."""

    def __init__(self, max_entries: int = 512) -> None:
        self._store: dict[str, tuple[float, Any]] = {}
        self._max = max_entries

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        if len(self._store) >= self._max:
            now = time.monotonic()
            expired = [k for k, (exp, _) in self._store.items() if exp <= now]
            for k in expired:
                self._store.pop(k, None)
            if len(self._store) >= self._max:
                oldest = min(self._store, key=lambda k: self._store[k][0])
                self._store.pop(oldest, None)
        self._store[key] = (time.monotonic() + ttl_seconds, value)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)


# Shared hot caches. Places data is expensive (billable) so it gets its own.
memory_cache = TTLCache()
places_cache = TTLCache(max_entries=256)


def get_cache(key: str) -> dict[str, Any] | None:
    hot = memory_cache.get(key)
    if hot is not None:
        return hot
    row = get_cached_response(key, ttl_seconds=get_settings().cache_ttl_seconds)
    if row is not None:
        memory_cache.set(key, row, get_settings().cache_ttl_seconds)
    return row


def set_cache(key: str, payload: dict[str, Any]) -> None:
    memory_cache.set(key, payload, get_settings().cache_ttl_seconds)
    set_cached_response(key, payload)


def purge_expired() -> int:
    """Drop stale SQLite cache rows so the demo DB stays small."""
    return purge_expired_cache(get_settings().cache_ttl_seconds)


def reset_caches_for_tests() -> None:
    memory_cache.clear()
    places_cache.clear()
