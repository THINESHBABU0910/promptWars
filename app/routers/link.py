"""Caregiver ↔ recovery pairing codes and alert feed."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import repos
from app.schemas import AlertOut, LinkClaim, LinkCodeCreate, LinkOut
from app.services import notify

router = APIRouter(prefix="/api/link", tags=["link"])


@router.post("/code", response_model=LinkOut)
def create_code(payload: LinkCodeCreate) -> LinkOut:
    if not repos.get_profile(payload.profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    row = repos.create_link_code(payload.profile_id)
    return LinkOut(**row)


@router.post("/claim", response_model=LinkOut)
def claim_code(payload: LinkClaim) -> LinkOut:
    if not repos.get_profile(payload.caregiver_profile_id):
        raise HTTPException(status_code=404, detail="Caregiver profile not found")
    row = repos.claim_link_code(payload.code, payload.caregiver_profile_id)
    if not row:
        raise HTTPException(status_code=404, detail="Invalid or already claimed code")
    return LinkOut(**row)


@router.get("/status/{profile_id}")
def link_status(profile_id: str) -> dict | None:
    profile = repos.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    if profile.get("mode") == "caregiver":
        row = repos.get_link_for_caregiver(profile_id)
    else:
        row = repos.get_link_for_recovery(profile_id)
    return dict(row) if row else None


@router.get("/alerts/{profile_id}", response_model=list[AlertOut])
def alerts(profile_id: str) -> list[AlertOut]:
    profile = repos.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    if profile.get("mode") == "caregiver":
        rows = notify.list_for_caregiver(profile_id)
    else:
        rows = notify.list_for_recovery(profile_id)
    return [AlertOut(**r) for r in rows]
