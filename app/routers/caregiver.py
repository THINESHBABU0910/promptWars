"""M3 — Caregiver mode."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import CaregiverDigestRequest, CaregiverDigestResponse
from app.services.caregiver_svc import build_digest

router = APIRouter(prefix="/api/caregiver", tags=["caregiver"])


@router.post("/digest", response_model=CaregiverDigestResponse)
async def caregiver_digest(payload: CaregiverDigestRequest) -> CaregiverDigestResponse:
    result = await build_digest(payload.profile_id)
    if result.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Profile not found")
    return CaregiverDigestResponse(**result)
