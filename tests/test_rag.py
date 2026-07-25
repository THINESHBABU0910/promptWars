"""RAG retrieval and citation integrity."""

import pytest

from app.services.rag import get_kb


@pytest.mark.asyncio
async def test_lexical_retrieve_finds_overdose_content():
    kb = get_kb()
    hits = kb.lexical_retrieve("opioid overdose breathing signs", k=3)
    assert hits
    assert any("overdose" in h["topic"] or "overdose" in h["id"] for h in hits)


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
