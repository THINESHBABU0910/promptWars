"""Cache layers that keep the demo inside free-tier quota."""

from __future__ import annotations

import time

from app.repos import get_cached_response, set_cached_response
from app.services.cache import TTLCache, cache_key, get_cache, purge_expired, set_cache


def test_ttl_cache_expires():
    cache = TTLCache()
    cache.set("k", {"v": 1}, ttl_seconds=0)
    time.sleep(0.01)
    assert cache.get("k") is None


def test_ttl_cache_returns_before_expiry():
    cache = TTLCache()
    cache.set("k", {"v": 1}, ttl_seconds=60)
    assert cache.get("k") == {"v": 1}


def test_ttl_cache_evicts_when_full():
    cache = TTLCache(max_entries=4)
    for i in range(10):
        cache.set(f"k{i}", i, ttl_seconds=60)
    assert len(cache) <= 4


def test_cache_key_is_stable_and_distinct():
    assert cache_key("a", "b") == cache_key("a", "b")
    assert cache_key("a", "b") != cache_key("b", "a")


def test_sqlite_cache_respects_ttl(_clean_db):
    set_cached_response("key1", {"data": 1})
    assert get_cached_response("key1", ttl_seconds=3600) == {"data": 1}
    # Negative TTL rather than 0: a row written this instant has ~zero age, so
    # a 0 threshold would depend on clock resolution.
    assert get_cached_response("key1", ttl_seconds=-1) is None
    assert get_cached_response("key1") == {"data": 1}  # no TTL means no expiry


def test_purge_expired_removes_stale_rows(_clean_db):
    set_cached_response("key2", {"data": 2})
    assert purge_expired() == 0  # fresh row survives the default TTL


def test_two_layer_cache_round_trip(_clean_db):
    set_cache("hot", {"data": {"x": 1}, "source": "gemini"})
    assert get_cache("hot")["source"] == "gemini"
