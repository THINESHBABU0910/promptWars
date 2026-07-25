"""Emergency script generation."""

from __future__ import annotations

from typing import Any

from app import repos
from app.services import prompts
from app.services.drafts import ScriptDraft
from app.services.gemini import get_gemini, load_fallbacks
from app.services.grounding import validate_plain_text
from app.services.safety import triage


async def generate_script(profile_id: str, scenario: str) -> dict[str, Any]:
    profile = repos.get_profile(profile_id)
    if not profile:
        return {"error": "not_found"}

    fallbacks = load_fallbacks()
    safety = triage(scenario)
    if safety.crisis:
        return {
            "scenario": scenario,
            "script": safety.message,
            "practice_prompt": "Call emergency services if anyone is in immediate danger.",
            "source": "crisis",
            "crisis": True,
            "helplines": safety.helplines,
        }

    prompt = prompts.script_prompt(profile, scenario)
    draft, source = await get_gemini().generate_structured(
        prompt,
        ScriptDraft,
        cache_namespace=f"script:{scenario}:{profile['substance']}",
    )

    if draft and validate_plain_text(draft.script):
        return {
            "scenario": scenario,
            "script": draft.script,
            "practice_prompt": draft.practice_prompt,
            "source": source,
            "crisis": False,
            "helplines": fallbacks.get("helplines", []),
        }

    bank = fallbacks.get("scripts", {}).get(scenario, {})
    return {
        "scenario": scenario,
        "script": bank.get("script", "I need to stay with my recovery plan right now."),
        "practice_prompt": bank.get("practice_prompt", "Practice the script once out loud."),
        "source": "fallback",
        "crisis": False,
        "helplines": fallbacks.get("helplines", []),
    }
