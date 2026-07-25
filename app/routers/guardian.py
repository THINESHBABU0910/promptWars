"""Guardian Mode — proactive risk check and ambient classification."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import get_settings
from app.schemas import GuardianCheckRequest, GuardianCheckResponse
from app.services import guardian as guardian_svc

router = APIRouter(prefix="/api/guardian", tags=["guardian"])


@router.post("/check", response_model=GuardianCheckResponse)
async def check(payload: GuardianCheckRequest) -> GuardianCheckResponse:
    result = await guardian_svc.check_risk(payload.profile_id, lat=payload.lat, lng=payload.lng)
    if result.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Profile not found")
    return GuardianCheckResponse(**result)


@router.post("/drill", response_model=GuardianCheckResponse)
async def drill(payload: GuardianCheckRequest) -> GuardianCheckResponse:
    """Demonstrate a nudge on demand. Alerts nobody and persists nothing."""
    result = await guardian_svc.simulate_high_risk(payload.profile_id)
    if result.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Profile not found")
    return GuardianCheckResponse(**result)


@router.get("/thresholds")
def thresholds() -> dict:
    return guardian_svc.explain({})


@router.post("/ambient", response_model=GuardianCheckResponse)
async def ambient(
    profile_id: str = Form(...),
    file: UploadFile = File(...),
    lat: float | None = Form(default=None),
    lng: float | None = Form(default=None),
) -> GuardianCheckResponse:
    mime = (file.content_type or "audio/webm").split(";", 1)[0].strip().lower()
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty audio upload")
    max_bytes = get_settings().max_ambient_bytes
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Audio too large (max {max_bytes // (1024 * 1024)}MB)",
        )
    # Audio is classified in memory only — never written to disk.
    result = await guardian_svc.process_ambient(
        profile_id,
        audio_bytes=data,
        mime_type=mime,
        lat=lat,
        lng=lng,
    )
    if result.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Profile not found")
    return GuardianCheckResponse(**result)
