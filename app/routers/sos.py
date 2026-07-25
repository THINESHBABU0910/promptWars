"""M1 — SOS panic button."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import SosRequest, SosResponse
from app.services.interventions import run_sos

router = APIRouter(prefix="/api/sos", tags=["sos"])


@router.post("", response_model=SosResponse)
async def sos_intervention(payload: SosRequest) -> SosResponse:
    result = await run_sos(
        payload.profile_id,
        payload.intensity,
        payload.note,
        lat=payload.lat,
        lng=payload.lng,
        share_location=payload.share_location,
    )
    if result.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Profile not found")
    return SosResponse(**result)
