"""M3 — Caregiver mode: checklist, language, urge digest."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import repos
from app.schemas import CaregiverDigestRequest, CaregiverDigestResponse
from app.services import prompts
from app.services.gemini import get_gemini, load_fallbacks, parse_json_loose

router = APIRouter(prefix="/api/caregiver", tags=["caregiver"])


def _risk_from_summary(summary: dict) -> str:
    count = int(summary.get("count") or 0)
    avg = float(summary.get("average_intensity") or 0)
    mx = int(summary.get("max_intensity") or 0)
    if mx >= 5 or (count >= 5 and avg >= 3.5):
        return "elevated"
    if count >= 2 or avg >= 2.5 or mx >= 4:
        return "moderate"
    return "low"


@router.post("/digest", response_model=CaregiverDigestResponse)
async def caregiver_digest(payload: CaregiverDigestRequest) -> CaregiverDigestResponse:
    profile = repos.get_profile(payload.profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    summary = repos.urge_summary(payload.profile_id, days=7)
    fallbacks = load_fallbacks()
    care = fallbacks.get("caregiver", {})
    risk = _risk_from_summary(summary)

    prompt = prompts.caregiver_digest_prompt(profile, summary)
    text, source = await get_gemini().generate_text(
        prompt,
        cache_namespace=f"caregiver:{payload.profile_id}:{summary.get('count')}",
        use_cache=False,
    )
    parsed = parse_json_loose(text) if text else None

    if parsed and parsed.get("digest"):
        digest = str(parsed["digest"])
        risk_level = str(parsed.get("risk_level", risk))
        if risk_level not in {"low", "moderate", "elevated"}:
            risk_level = risk
        src = source
    else:
        digest = care.get(f"digest_{risk}", care.get("digest_moderate", ""))
        risk_level = risk
        src = "fallback"

    return CaregiverDigestResponse(
        checklist=list(care.get("checklist", [])),
        say=list(care.get("say", [])),
        never_say=list(care.get("never_say", [])),
        digest=digest,
        risk_level=risk_level,  # type: ignore[arg-type]
        source=src,  # type: ignore[arg-type]
        helplines=fallbacks.get("helplines", []),
        summary=summary,
    )
