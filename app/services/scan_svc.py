"""Multimodal safety scan."""

from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.services import prompts
from app.services.drafts import ScanDraft
from app.services.gemini import get_gemini, load_fallbacks
from app.services.grounding import validate_plain_text
from app.services.safety import triage

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


async def analyze_image(
    data: bytes,
    content_type: str,
    filename: str | None,
) -> dict[str, Any]:
    settings = get_settings()
    fallbacks = load_fallbacks()
    scan_fb = fallbacks.get("scan", {})
    disclaimer = scan_fb.get(
        "disclaimer",
        "Educational support only — not a medical diagnosis.",
    )

    ctype = (content_type or "").lower()
    if ctype not in ALLOWED_TYPES:
        return {
            "error": "bad_type",
            "detail": "Unsupported file type. Upload JPEG, PNG, WEBP, or GIF.",
        }
    if not data:
        return {"error": "empty", "detail": "Empty upload"}
    if len(data) > settings.max_upload_bytes:
        return {"error": "too_large", "detail": "Image too large (max 4MB)"}

    safety = triage(filename or "")
    if safety.crisis:
        return {
            "risk_level": "crisis",
            "summary": safety.message,
            "guidance": ["Call 112 if anyone is unresponsive or not breathing"],
            "disclaimer": disclaimer,
            "source": "crisis",
            "crisis": True,
            "helplines": safety.helplines,
        }

    draft, source = await get_gemini().generate_multimodal_structured(
        prompts.scan_prompt(),
        ScanDraft,
        image_bytes=data,
        mime_type=ctype,
    )

    if draft and validate_plain_text(draft.summary):
        return {
            "risk_level": draft.risk_level,
            "summary": draft.summary,
            "guidance": [str(g) for g in draft.guidance][:6],
            "disclaimer": disclaimer,
            "source": source,
            "crisis": False,
            "helplines": fallbacks.get("helplines", []),
        }

    return {
        "risk_level": "unknown",
        "summary": scan_fb.get("summary", ""),
        "guidance": list(scan_fb.get("guidance", [])),
        "disclaimer": disclaimer,
        "source": "fallback",
        "crisis": False,
        "helplines": fallbacks.get("helplines", []),
    }
