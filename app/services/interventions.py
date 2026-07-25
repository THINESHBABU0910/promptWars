"""SOS intervention business logic."""

from __future__ import annotations

from typing import Any

from app import repos
from app.config import get_settings
from app.security import redact_pii, wrap_untrusted
from app.services import prompts
from app.services.drafts import SosDraft
from app.services.gemini import get_gemini, load_fallbacks
from app.services.grounding import validate_plain_text
from app.services.notify import notify_caregivers
from app.services.safety import triage


async def run_sos(
    profile_id: str,
    intensity: int,
    note: str | None,
    *,
    lat: float | None = None,
    lng: float | None = None,
    share_location: bool = False,
) -> dict[str, Any]:
    profile = repos.get_profile(profile_id)
    if not profile:
        return {"error": "not_found"}

    clean_note = redact_pii(note or "")
    safety = triage(clean_note)
    urge = repos.log_urge(profile_id, intensity, clean_note or None)
    fallbacks = load_fallbacks()

    if intensity >= 4 or safety.crisis:
        notify_caregivers(
            profile_id,
            kind="sos",
            title="SOS activated" if not safety.crisis else "Crisis support activated",
            body=(
                f"Intensity {intensity} grounding started."
                + (" Location shared (coarse)." if share_location and lat is not None else "")
            ),
            intensity=intensity,
            lat=lat if share_location else None,
            lng=lng if share_location else None,
        )

    breathing_seconds = get_settings().breathing_seconds
    if safety.crisis:
        return {
            "intervention": safety.message,
            "breathing_seconds": breathing_seconds,
            "crisis": True,
            "helplines": safety.helplines,
            "source": "crisis",
            "urge_id": urge["id"],
        }

    note_block = wrap_untrusted(clean_note, "URGE_NOTE") if clean_note else None
    prompt = prompts.sos_prompt(profile, intensity, note_block)
    draft, source = await get_gemini().generate_structured(
        prompt,
        SosDraft,
        cache_namespace=f"sos:{profile['substance']}:{intensity}",
    )

    text = draft.intervention if draft else ""
    if not validate_plain_text(text):
        bank = fallbacks.get("sos", {})
        text = bank.get(profile["substance"]) or bank.get("default", "")
        source = "fallback"

    return {
        "intervention": text,
        "breathing_seconds": breathing_seconds,
        "crisis": False,
        "helplines": fallbacks.get("helplines", []),
        "source": source,
        "urge_id": urge["id"],
    }
