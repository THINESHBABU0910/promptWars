"""Voice intent classification — crisis gate first, then structured AI."""

from __future__ import annotations

from typing import Any

from app.security import redact_pii, wrap_untrusted
from app.services.drafts import IntentDraft, IntentSlots
from app.services.gemini import get_gemini, load_fallbacks
from app.services.safety import triage


async def classify_intent(transcript: str, *, current_route: str = "dashboard") -> dict[str, Any]:
    clean = redact_pii((transcript or "").strip())
    fallbacks = load_fallbacks()

    safety = triage(clean)
    if safety.crisis:
        return {
            "intent": "open_sos",
            "route": "sos",
            "slots": {},
            "spoken_confirmation": "Opening crisis support now.",
            "crisis": True,
            "helplines": safety.helplines,
            "message": safety.message,
            "source": "crisis",
        }

    if not clean:
        return {
            "intent": "unknown",
            "route": "none",
            "slots": {},
            "spoken_confirmation": "I did not catch that. Try saying help me, or what can I say.",
            "crisis": False,
            "helplines": fallbacks.get("helplines", []),
            "source": "fallback",
        }

    prompt = (
        "You classify voice commands for a recovery support app.\n"
        f"Current screen: {current_route}.\n"
        "Pick intent and route only from the allowed enums.\n"
        "If unclear, use intent=unknown and route=none.\n"
        "Never invent actions outside the schema.\n"
        "If the user asks to find a place, set intent=find_help_nearby and fill "
        "slots.place_kind; put a named venue in slots.place_query.\n"
        "spoken_confirmation must be one short supportive sentence.\n\n"
        f"{wrap_untrusted(clean, 'TRANSCRIPT')}"
    )
    # Deterministic at temperature 0.1, so caching identical commands is safe
    # and keeps a repetitive demo well inside free-tier quota.
    draft, source = await get_gemini().generate_structured(
        prompt,
        IntentDraft,
        cache_namespace=f"intent:{current_route}:{clean.lower()[:80]}",
        temperature=0.1,
    )

    if draft is None:
        return {
            "intent": "unknown",
            "route": "none",
            "slots": {},
            "spoken_confirmation": "I did not catch that. Say help me, go to scripts, or what can I say.",
            "crisis": False,
            "helplines": fallbacks.get("helplines", []),
            "source": "fallback",
        }

    slots = draft.slots if isinstance(draft.slots, IntentSlots) else IntentSlots()
    return {
        "intent": draft.intent,
        "route": draft.route,
        "slots": slots.model_dump(),
        "spoken_confirmation": draft.spoken_confirmation or "Okay.",
        "crisis": False,
        "helplines": fallbacks.get("helplines", []),
        "source": source,
    }
