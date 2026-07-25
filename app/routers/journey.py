"""M6 — Journey insights (P2, lightweight)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import repos
from app.schemas import JourneyResponse, ProfileOut
from app.services import prompts
from app.services.gemini import get_gemini, load_fallbacks

router = APIRouter(prefix="/api/journey", tags=["journey"])


@router.get("/{profile_id}", response_model=JourneyResponse)
async def journey(profile_id: str) -> JourneyResponse:
    profile = repos.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    summary = repos.urge_summary(profile_id, days=7)
    fallbacks = load_fallbacks()
    default_reflection = fallbacks.get("journey", {}).get("reflection", "")

    prompt = prompts.journey_prompt(profile, summary)
    text, source = await get_gemini().generate_text(
        prompt,
        cache_namespace=f"journey:{profile_id}:{summary.get('count')}",
        use_cache=False,
    )
    reflection = text or default_reflection
    src = source if text else "fallback"

    return JourneyResponse(
        profile=ProfileOut(**profile),
        days_sober=int(profile["days_sober"]),
        urge_summary=summary,
        reflection=reflection,
        source=src,  # type: ignore[arg-type]
    )
