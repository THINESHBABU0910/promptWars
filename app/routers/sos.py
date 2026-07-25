"""M1 — SOS panic button interventions."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import repos
from app.schemas import SosRequest, SosResponse
from app.security import redact_pii, wrap_untrusted
from app.services import prompts
from app.services.gemini import get_gemini, load_fallbacks
from app.services.safety import triage

router = APIRouter(prefix="/api/sos", tags=["sos"])


@router.post("", response_model=SosResponse)
async def sos_intervention(payload: SosRequest) -> SosResponse:
    profile = repos.get_profile(payload.profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    note = redact_pii(payload.note or "")
    safety = triage(note)
    urge = repos.log_urge(payload.profile_id, payload.intensity, note or None)
    fallbacks = load_fallbacks()

    if safety.crisis:
        return SosResponse(
            intervention=safety.message,
            breathing_seconds=60,
            crisis=True,
            helplines=safety.helplines,
            source="crisis",
            urge_id=urge["id"],
        )

    note_block = wrap_untrusted(note, "URGE_NOTE") if note else None
    prompt = prompts.sos_prompt(profile, payload.intensity, note_block)
    text, source = await get_gemini().generate_text(
        prompt,
        cache_namespace=f"sos:{profile['substance']}:{payload.intensity}",
    )

    if not text:
        bank = fallbacks.get("sos", {})
        text = bank.get(profile["substance"]) or bank.get("default", "")
        source = "fallback"

    return SosResponse(
        intervention=text,
        breathing_seconds=60,
        crisis=False,
        helplines=fallbacks.get("helplines", []),
        source=source,  # type: ignore[arg-type]
        urge_id=urge["id"],
    )
