"""RAG retrieval and citation integrity."""

import pytest

from app.services.rag import get_kb, reset_kb_for_tests


@pytest.mark.asyncio
async def test_lexical_retrieve_finds_overdose_content():
    kb = get_kb()
    hits = kb.lexical_retrieve("opioid overdose breathing signs", k=3)
    assert hits
    assert any("overdose" in h["topic"] or "overdose" in h["id"] for h in hits)


@pytest.mark.asyncio
async def test_embeddings_cache_avoids_repeat_api(tmp_path, monkeypatch, mock_gemini):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app.config import get_settings

    get_settings.cache_clear()
    reset_kb_for_tests()

    calls = {"n": 0}
    original = mock_gemini.embed_texts

    async def counting_embed(texts):
        calls["n"] += 1
        return await original(texts)

    mock_gemini.embed_texts = counting_embed

    kb = get_kb()
    await kb.ensure_embeddings()
    assert calls["n"] == 1
    assert any(kb.embeddings)

    reset_kb_for_tests()
    kb2 = get_kb()
    await kb2.ensure_embeddings()
    assert calls["n"] == 1, "second startup should load disk cache, not re-embed"
    assert len(kb2.embeddings) == len(kb2.passages)
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_learn_returns_citations(client, mock_gemini):
    res = client.post(
        "/api/learn",
        json={"question": "How do I ride out a craving urge?"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["answer"]
    assert data["grounded"] is True
    assert isinstance(data["citations"], list)
    assert data["citations"], "expected at least one citation"


@pytest.mark.asyncio
async def test_learn_crisis_bypasses_model(client, mock_gemini):
    res = client.post(
        "/api/learn",
        json={"question": "I want to kill myself"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["crisis"] is True
    assert data["source"] == "crisis"
    assert data["helplines"]


def test_topics_endpoint(client):
    res = client.get("/api/learn/topics")
    assert res.status_code == 200
    data = res.json()
    assert "craving" in data["topics"]
    assert len(data["passages"]) >= 10
