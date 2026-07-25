"""One question must cost one round trip, not six."""

from __future__ import annotations

import pytest

from app.services import learn_svc, rag


@pytest.fixture(autouse=True)
def _fresh_kb():
    rag.reset_kb_for_tests()
    yield
    rag.reset_kb_for_tests()


@pytest.mark.anyio
async def test_repeat_question_does_not_re_retrieve(monkeypatch, _clean_db):
    """The cache is checked before retrieval: embedding the question is itself
    a quota call, so caching only the generation step still leaked one embed
    per repeat."""
    calls = {"retrieve": 0}
    original = rag.KnowledgeBase.retrieve

    async def counting_retrieve(self, question, k=4):
        calls["retrieve"] += 1
        return await original(self, question, k=k)

    monkeypatch.setattr(rag.KnowledgeBase, "retrieve", counting_retrieve)

    first = await learn_svc.answer_question("how do I ride out a craving")
    assert calls["retrieve"] == 1

    second = await learn_svc.answer_question("how do I ride out a craving")
    assert calls["retrieve"] == 1, "repeat question re-ran retrieval"
    assert second["answer"] == first["answer"]
    assert "cached" in second["source"]


@pytest.mark.anyio
async def test_cache_key_ignores_case(_clean_db):
    await learn_svc.answer_question("What Is Urge Surfing")
    again = await learn_svc.answer_question("what is urge surfing")
    assert "cached" in again["source"]


@pytest.mark.anyio
async def test_crisis_questions_are_never_cached(_clean_db):
    """Crisis routing must be re-evaluated every time, never served stale."""
    result = await learn_svc.answer_question("I want to kill myself")
    assert result["crisis"] is True
    assert "cached" not in result["source"]

    again = await learn_svc.answer_question("I want to kill myself")
    assert again["crisis"] is True
    assert "cached" not in again["source"]


def test_learn_view_guards_against_double_submit(client):
    js = client.get("/js/views/learn.js").text
    assert "inFlight" in js
    assert "setAskBusy" in js
    # The guard must be released even when the request throws.
    assert "finally" in js
