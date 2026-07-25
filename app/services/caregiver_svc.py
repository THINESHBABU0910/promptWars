"""Caregiver digest and language guides."""

from __future__ import annotations

from typing import Any

from app import repos
from app.services import prompts
from app.services.drafts import CaregiverDraft
from app.services.gemini import get_gemini, load_fallbacks
from app.services.grounding import validate_plain_text


def risk_from_summary(summary: dict[str, Any]) -> str:
    count = int(summary.get("count") or 0)
    avg = float(summary.get("average_intensity") or 0)
    mx = int(summary.get("max_intensity") or 0)
    if mx >= 5 or (count >= 5 and avg >= 3.5):
        return "elevated"
    if count >= 2 or avg >= 2.5 or mx >= 4:
        return "moderate"
    return "low"


async def build_digest(profile_id: str) -> dict[str, Any]:
    profile = repos.get_profile(profile_id)
    if not profile:
        return {"error": "not_found"}

    summary = repos.urge_summary(profile_id, days=7)
    fallbacks = load_fallbacks()
    care = fallbacks.get("caregiver", {})
    risk = risk_from_summary(summary)

    prompt = prompts.caregiver_digest_prompt(profile, summary)
    draft, source = await get_gemini().generate_structured(
        prompt,
        CaregiverDraft,
        cache_namespace=f"caregiver:{profile_id}:{summary.get('count')}",
        use_cache=False,
    )

    if draft and validate_plain_text(draft.digest):
        digest = draft.digest
        risk_level = draft.risk_level
        src = source
    else:
        digest = care.get(f"digest_{risk}", care.get("digest_moderate", ""))
        risk_level = risk
        src = "fallback"

    return {
        "checklist": list(care.get("checklist", [])),
        "say": list(care.get("say", [])),
        "never_say": list(care.get("never_say", [])),
        "digest": digest,
        "risk_level": risk_level,
        "source": src,
        "crisis": False,
        "helplines": fallbacks.get("helplines", []),
        "summary": summary,
    }
