"""Learn Hub RAG with structural grounding."""

from __future__ import annotations

from typing import Any

from app.security import redact_pii, wrap_untrusted
from app.services import prompts
from app.services.cache import cache_key, get_cache, set_cache
from app.services.drafts import LearnDraft
from app.services.gemini import get_gemini, load_fallbacks
from app.services.grounding import validate_learn_answer
from app.services.rag import get_kb
from app.services.safety import triage


def list_library() -> dict[str, Any]:
    kb = get_kb()
    topics = sorted({p["topic"] for p in kb.passages})
    return {
        "topics": topics,
        "passages": [
            {
                "id": p["id"],
                "title": p["title"],
                "topic": p["topic"],
                "text": p["text"],
                "source": p["source"],
            }
            for p in kb.passages
        ],
    }


async def answer_question(question: str) -> dict[str, Any]:
    clean = redact_pii(question.strip())
    fallbacks = load_fallbacks()

    # Checked before retrieval: embedding the question is itself a quota call,
    # so caching only the generation step still burned an embed per repeat.
    response_key = cache_key("learn:response", clean.lower())
    cached = get_cache(response_key)
    if cached:
        return {**cached, "source": f"{cached.get('source', 'cache')} (cached)"}

    safety = triage(clean)
    if safety.crisis:
        return {
            "answer": safety.message,
            "citations": [],
            "grounded": True,
            "source": "crisis",
            "crisis": True,
            "helplines": safety.helplines,
        }

    kb = get_kb()
    passages = await kb.retrieve(clean, k=4)
    no_sources = fallbacks.get("learn", {}).get(
        "no_sources",
        "I don't have that in my sources.",
    )
    if not passages:
        payload = {
            "answer": no_sources,
            "citations": [],
            "grounded": False,
            "source": "fallback",
            "crisis": False,
            "helplines": fallbacks.get("helplines", []),
        }
        set_cache(response_key, payload)
        return payload

    prompt = prompts.learn_prompt(wrap_untrusted(clean, "QUESTION"), passages)
    draft, source = await get_gemini().generate_structured(
        prompt,
        LearnDraft,
        cache_namespace=f"learn:{clean.lower()[:80]}",
        temperature=0.2,
    )

    if draft:
        answer, citations, grounded = validate_learn_answer(
            draft.answer,
            draft.citation_ids,
            passages,
        )
        if grounded or answer.lower().startswith("i don't have that"):
            payload = {
                "answer": answer,
                "citations": citations,
                "grounded": grounded,
                "source": source,
                "crisis": False,
                "helplines": fallbacks.get("helplines", []),
            }
            set_cache(response_key, payload)
            return payload

    # Cached too: without this, a question that always lands here re-ran the
    # retrieval embedding on every single ask.
    top = passages[0]
    payload = {
        "answer": f"{top['text']} (From: {top['title']})",
        "citations": [{"id": top["id"], "title": top["title"], "source": top["source"]}],
        "grounded": True,
        "source": "fallback",
        "crisis": False,
        "helplines": fallbacks.get("helplines", []),
    }
    set_cache(response_key, payload)
    return payload
