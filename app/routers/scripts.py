"""M2 — Emergency script studio."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import repos
from app.schemas import ScriptRequest, ScriptResponse
from app.services import prompts
from app.services.gemini import get_gemini, load_fallbacks, parse_json_loose
from app.services.safety import triage

router = APIRouter(prefix="/api/scripts", tags=["scripts"])


@router.post("", response_model=ScriptResponse)
async def generate_script(payload: ScriptRequest) -> ScriptResponse:
    profile = repos.get_profile(payload.profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    fallbacks = load_fallbacks()
    safety = triage(payload.scenario)
    if safety.crisis:
        return ScriptResponse(
            scenario=payload.scenario,
            script=safety.message,
            practice_prompt="Call emergency services if anyone is in immediate danger.",
            source="crisis",
            crisis=True,
            helplines=safety.helplines,
        )

    prompt = prompts.script_prompt(profile, payload.scenario)
    text, source = await get_gemini().generate_text(
        prompt,
        cache_namespace=f"script:{payload.scenario}:{profile['substance']}",
    )
    parsed = parse_json_loose(text) if text else None

    if not parsed or "script" not in parsed:
        bank = fallbacks.get("scripts", {}).get(payload.scenario, {})
        return ScriptResponse(
            scenario=payload.scenario,
            script=bank.get("script", "I need to stay with my recovery plan right now."),
            practice_prompt=bank.get(
                "practice_prompt",
                "Practice the script once out loud.",
            ),
            source="fallback",
            helplines=fallbacks.get("helplines", []),
        )

    return ScriptResponse(
        scenario=payload.scenario,
        script=str(parsed["script"]),
        practice_prompt=str(parsed.get("practice_prompt", "Practice once out loud.")),
        source=source,  # type: ignore[arg-type]
        helplines=fallbacks.get("helplines", []),
    )
