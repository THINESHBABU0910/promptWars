"""Nothing may break when a key is throttled or a provider is missing."""

from __future__ import annotations

import pytest

from app.config import get_settings
from app.services.providers.chain import ProviderChain, reset_chain_for_tests


class FakeProvider:
    """Minimal stand-in matching the Provider protocol."""

    def __init__(self, name, *, embeddings=True, fail_with=None, vector=None):
        self.name = name
        self.configured = True
        self.supports_vision = True
        self.supports_embeddings = embeddings
        self.calls = 0
        self._fail_with = fail_with
        self._vector = vector or [0.1, 0.2, 0.3]

    async def embed(self, texts):
        self.calls += 1
        if self._fail_with:
            raise self._fail_with
        return [list(self._vector) for _ in texts]


def _bare_chain(monkeypatch):
    for key in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "SIFY_API_KEY", "OLLAMA_API_KEY"):
        monkeypatch.setenv(key, "")
    get_settings.cache_clear()
    reset_chain_for_tests()
    return ProviderChain()


@pytest.mark.anyio
async def test_embeddings_fall_through_to_next_provider(monkeypatch, _clean_db):
    """A 429 on the first embedding provider must not lose the request."""
    chain = _bare_chain(monkeypatch)
    throttled = FakeProvider("gemini-1", fail_with=RuntimeError("429 quota exceeded"))
    backup = FakeProvider("sify", vector=[0.9, 0.8, 0.7])
    chain._providers = [throttled, backup]

    vectors = await chain.embed_texts(["what is urge surfing"])
    assert vectors == [[0.9, 0.8, 0.7]]
    assert throttled.calls == 1
    assert backup.calls == 1


@pytest.mark.anyio
async def test_providers_without_embedding_support_are_skipped(monkeypatch, _clean_db):
    """Ollama has no embedding model; calling it would waste a failure."""
    chain = _bare_chain(monkeypatch)
    no_embeddings = FakeProvider("ollama", embeddings=False)
    capable = FakeProvider("sify")
    chain._providers = [no_embeddings, capable]

    await chain.embed_texts(["hello"])
    assert no_embeddings.calls == 0
    assert capable.calls == 1


@pytest.mark.anyio
async def test_embeddings_are_cached(monkeypatch, _clean_db):
    """Repeat questions must not spend embedding quota."""
    chain = _bare_chain(monkeypatch)
    provider = FakeProvider("gemini-1")
    chain._providers = [provider]

    first = await chain.embed_texts(["same question"])
    second = await chain.embed_texts(["same question"])
    assert first == second
    assert provider.calls == 1


@pytest.mark.anyio
async def test_embeddings_return_empty_when_everything_fails(monkeypatch, _clean_db):
    """Empty vectors are safe: RAG falls back to lexical retrieval."""
    chain = _bare_chain(monkeypatch)
    chain._providers = [FakeProvider("gemini-1", fail_with=RuntimeError("429"))]
    assert await chain.embed_texts(["q"]) == [[]]


@pytest.mark.anyio
async def test_learn_still_answers_without_any_ai(client, _clean_db):
    """No keys configured at all — Learn must still return grounded content."""
    res = client.post(
        "/api/learn", json={"profile_id": None, "question": "how do I ride a craving"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["answer"]
    assert body["helplines"]


@pytest.mark.anyio
async def test_sos_still_answers_without_any_ai(client, profile):
    res = client.post("/api/sos", json={"profile_id": profile["id"], "intensity": 4})
    assert res.status_code == 200
    body = res.json()
    assert body["intervention"]
    assert body["source"] == "fallback"
    assert body["helplines"]


def test_tts_degrades_without_credentials(client):
    """Browser speechSynthesis is the final fallback, so a 503 here is fine
    as long as it is a clean status the client can branch on."""
    res = client.post("/api/voice/tts", data={"text": "stay with me"})
    assert res.status_code in (200, 503)


def test_client_falls_back_to_browser_speech(client):
    js = client.get("/js/voice.js").text
    # speakEmpathic must catch a failed server TTS and use speechSynthesis.
    assert "speechSynthesis" in js
    assert "await speak(text)" in js


def test_client_retries_rate_limited_requests(client):
    js = client.get("/js/api.js").text
    assert "apiWithBackoff" in js
    assert "Retry-After" in js
    assert "429" in js
