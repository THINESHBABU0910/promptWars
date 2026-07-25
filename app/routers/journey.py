"""M6 — Journey insights."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import JourneyResponse, ProfileOut
from app.services.journey_svc import build_journey

router = APIRouter(prefix="/api/journey", tags=["journey"])


@router.get("/{profile_id}", response_model=JourneyResponse)
async def journey(profile_id: str) -> JourneyResponse:
    result = await build_journey(profile_id)
    if result.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Profile not found")
    return JourneyResponse(
        profile=ProfileOut(**result["profile"]),
        days_sober=result["days_sober"],
        urge_summary=result["urge_summary"],
        urges=result.get("urges", []),
        reflection=result["reflection"],
        source=result["source"],
    )
