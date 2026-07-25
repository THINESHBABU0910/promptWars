"""Journey insights and urge timeline."""

from __future__ import annotations

from typing import Any

from app import repos
from app.services import prompts
from app.services.drafts import JourneyDraft
from app.services.gemini import get_gemini, load_fallbacks
from app.services.grounding import validate_plain_text


async def build_journey(profile_id: str) -> dict[str, Any]:
    profile = repos.get_profile(profile_id)
    if not profile:
        return {"error": "not_found"}

    summary = repos.urge_summary(profile_id, days=7)
    urges = repos.list_urges(profile_id, limit=20)
    fallbacks = load_fallbacks()
    default_reflection = fallbacks.get("journey", {}).get("reflection", "")

    prompt = prompts.journey_prompt(profile, summary)
    draft, source = await get_gemini().generate_structured(
        prompt,
        JourneyDraft,
        cache_namespace=f"journey:{profile_id}:{summary.get('count')}",
        use_cache=False,
    )

    if draft and validate_plain_text(draft.reflection):
        reflection = draft.reflection
        src = source
    else:
        reflection = default_reflection
        src = "fallback"

    return {
        "profile": profile,
        "days_sober": int(profile["days_sober"]),
        "urge_summary": summary,
        "urges": urges,
        "reflection": reflection,
        "source": src,
    }
