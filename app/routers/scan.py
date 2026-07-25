"""M5 — Multimodal safety scan for pills, labels, and messages."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.config import get_settings
from app.schemas import ScanResponse
from app.services import prompts
from app.services.gemini import get_gemini, load_fallbacks, parse_json_loose
from app.services.safety import triage

router = APIRouter(prefix="/api/scan", tags=["scan"])

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


@router.post("", response_model=ScanResponse)
async def safety_scan(file: UploadFile = File(...)) -> ScanResponse:
    settings = get_settings()
    fallbacks = load_fallbacks()
    scan_fb = fallbacks.get("scan", {})

    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload a JPEG, PNG, WEBP, or GIF image.",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty upload")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Image too large (max 4MB)")

    # Filename may carry injection-like text; triage it but do not trust it.
    safety = triage(file.filename or "")
    if safety.crisis:
        return ScanResponse(
            risk_level="crisis",
            summary=safety.message,
            guidance=["Call 112 if anyone is unresponsive or not breathing"],
            disclaimer=scan_fb.get("disclaimer", ""),
            source="crisis",
            crisis=True,
            helplines=safety.helplines,
        )

    prompt = prompts.scan_prompt()
    text, source = await get_gemini().generate_multimodal(
        prompt,
        image_bytes=data,
        mime_type=content_type,
    )
    parsed = parse_json_loose(text) if text else None

    if not parsed:
        return ScanResponse(
            risk_level="unknown",
            summary=scan_fb.get("summary", ""),
            guidance=list(scan_fb.get("guidance", [])),
            disclaimer=scan_fb.get("disclaimer", ""),
            source="fallback",
            helplines=fallbacks.get("helplines", []),
        )

    risk = str(parsed.get("risk_level", "unknown")).lower()
    if risk not in {"low", "moderate", "elevated", "unknown", "crisis"}:
        risk = "unknown"
    guidance = parsed.get("guidance") or scan_fb.get("guidance", [])
    if not isinstance(guidance, list):
        guidance = [str(guidance)]

    return ScanResponse(
        risk_level=risk,  # type: ignore[arg-type]
        summary=str(parsed.get("summary", scan_fb.get("summary", ""))),
        guidance=[str(g) for g in guidance][:6],
        disclaimer=scan_fb.get(
            "disclaimer",
            "Educational support only — not a medical diagnosis.",
        ),
        source=source,  # type: ignore[arg-type]
        helplines=fallbacks.get("helplines", []),
    )
