"""Provider chain construction, source naming, and circuit breaker behaviour."""

import time

from app.config import get_settings
from app.services.providers.chain import (
    RATE_LIMIT_MULTIPLIER,
    ProviderChain,
    _is_rate_limited,
    _source_name,
    reset_chain_for_tests,
)


def _no_keys(monkeypatch):
    for key in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "SIFY_API_KEY", "OLLAMA_API_KEY"):
        monkeypatch.setenv(key, "")
    get_settings.cache_clear()
    reset_chain_for_tests()


def test_chain_empty_without_keys(monkeypatch):
    _no_keys(monkeypatch)
    chain = ProviderChain()
    assert chain.configured is False
    assert chain.provider_names == []


def test_circuit_trip(monkeypatch):
    _no_keys(monkeypatch)
    chain = ProviderChain()
    chain._trip("ghost")
    assert chain._failures["ghost"] > time.monotonic()


def test_rate_limit_detection():
    assert _is_rate_limited(RuntimeError("429 Too Many Requests"))
    assert _is_rate_limited(RuntimeError("RESOURCE_EXHAUSTED: quota"))
    assert _is_rate_limited(RuntimeError("Rate limit reached for model"))
    assert not _is_rate_limited(RuntimeError("connection reset"))


def test_rate_limited_provider_backs_off_longer(monkeypatch):
    """A throttled key must stay out of rotation far longer than a flaky one."""
    _no_keys(monkeypatch)
    chain = ProviderChain()
    chain._trip("flaky", RuntimeError("connection reset"))
    chain._trip("throttled", RuntimeError("429 Too Many Requests"))
    base = get_settings().circuit_breaker_seconds
    assert chain._failures["throttled"] - chain._failures["flaky"] > base * (
        RATE_LIMIT_MULTIPLIER - 2
    )


def test_every_free_model_becomes_its_own_link(monkeypatch):
    """One throttled model must not disable the whole provider."""
    _no_keys(monkeypatch)
    monkeypatch.setenv("OLLAMA_API_KEY", "k")
    monkeypatch.setenv("OLLAMA_MODEL", "gemma4:31b")
    monkeypatch.setenv("OLLAMA_FALLBACK_MODELS", "gpt-oss:20b,qwen3:8b")
    monkeypatch.setenv("SIFY_API_KEY", "k")
    monkeypatch.setenv("SIFY_MODEL", "gpt-4.1-mini")
    monkeypatch.setenv("SIFY_FALLBACK_MODELS", "gpt-4o-mini")
    get_settings.cache_clear()
    reset_chain_for_tests()

    names = ProviderChain().provider_names
    assert names == ["sify", "sify:gpt-4o-mini", "ollama", "ollama:gpt-oss:20b", "ollama:qwen3:8b"]


def test_duplicate_models_are_not_registered_twice(monkeypatch):
    _no_keys(monkeypatch)
    monkeypatch.setenv("OLLAMA_API_KEY", "k")
    monkeypatch.setenv("OLLAMA_MODEL", "gemma4:31b")
    monkeypatch.setenv("OLLAMA_FALLBACK_MODELS", "gemma4:31b, gemma4:31b")
    get_settings.cache_clear()
    reset_chain_for_tests()
    assert ProviderChain().provider_names == ["ollama"]


def test_source_name_collapses_per_model_links():
    """The UI badge should say 'sify', not 'sify:gpt-4o-mini'."""
    assert _source_name("gemini-1") == "gemini"
    assert _source_name("gemini-2") == "gemini"
    assert _source_name("sify") == "sify"
    assert _source_name("sify:gpt-4o-mini") == "sify"
    assert _source_name("ollama:qwen3:8b") == "ollama"


def test_tripped_provider_is_skipped(monkeypatch):
    _no_keys(monkeypatch)
    monkeypatch.setenv("OLLAMA_API_KEY", "k")
    monkeypatch.setenv("OLLAMA_FALLBACK_MODELS", "gpt-oss:20b")
    get_settings.cache_clear()
    reset_chain_for_tests()

    chain = ProviderChain()
    assert len(chain._available()) == 2
    chain._trip("ollama")
    remaining = [p.name for p in chain._available()]
    assert remaining == ["ollama:gpt-oss:20b"]
