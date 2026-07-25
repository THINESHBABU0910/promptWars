"""M4 — Learn Hub with citation-constrained RAG."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import LearnRequest, LearnResponse
from app.security import redact_pii, wrap_untrusted
from app.services import prompts
from app.services.gemini import get_gemini, load_fallbacks, parse_json_loose
from app.services.rag import get_kb
from app.services.safety import triage

router = APIRouter(prefix="/api/learn", tags=["learn"])


@router.get("/topics")
async def list_topics() -> dict:
    kb = get_kb()
    topics = sorted({p["topic"] for p in kb.passages})
    return {
        "topics": topics,
        "passages": [
            {"id": p["id"], "title": p["title"], "topic": p["topic"]} for p in kb.passages
        ],
    }


@router.post("", response_model=LearnResponse)
async def learn_answer(payload: LearnRequest) -> LearnResponse:
    question = redact_pii(payload.question.strip())
    fallbacks = load_fallbacks()
    safety = triage(question)
    if safety.crisis:
        return LearnResponse(
            answer=safety.message,
            citations=[],
            grounded=True,
            source="crisis",
            crisis=True,
            helplines=safety.helplines,
        )

    kb = get_kb()
    passages = await kb.retrieve(question, k=4)
    if not passages:
        return LearnResponse(
            answer=fallbacks.get("learn", {}).get(
                "no_sources",
                "I don't have that in my sources.",
            ),
            citations=[],
            grounded=False,
            source="fallback",
            helplines=fallbacks.get("helplines", []),
        )

    prompt = prompts.learn_prompt(wrap_untrusted(question, "QUESTION"), passages)
    text, source = await get_gemini().generate_text(
        prompt,
        cache_namespace=f"learn:{question.lower()[:80]}",
        temperature=0.2,
    )
    parsed = parse_json_loose(text) if text else None

    by_id = {p["id"]: p for p in passages}
    if parsed and parsed.get("answer"):
        answer = str(parsed["answer"]).strip()
        citation_ids = parsed.get("citation_ids") or []
        citations = []
        for cid in citation_ids:
            if cid in by_id:
                p = by_id[cid]
                citations.append(
                    {"id": p["id"], "title": p["title"], "source": p["source"]}
                )
        if answer.lower().startswith("i don't have that in my sources"):
            return LearnResponse(
                answer=answer,
                citations=[],
                grounded=False,
                source=source,  # type: ignore[arg-type]
                helplines=fallbacks.get("helplines", []),
            )
        if not citations:
            citations = [
                {"id": p["id"], "title": p["title"], "source": p["source"]}
                for p in passages[:2]
            ]
        return LearnResponse(
            answer=answer,
            citations=citations,
            grounded=True,
            source=source,  # type: ignore[arg-type]
            helplines=fallbacks.get("helplines", []),
        )

    # Lexical fallback answer from top passage
    top = passages[0]
    return LearnResponse(
        answer=f"{top['text']} (From: {top['title']})",
        citations=[{"id": top["id"], "title": top["title"], "source": top["source"]}],
        grounded=True,
        source="fallback",
        helplines=fallbacks.get("helplines", []),
    )
