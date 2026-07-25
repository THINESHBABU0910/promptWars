"""M0 — Voice onboarding / recovery profile."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import repos
from app.schemas import ProfileCreate, ProfileOut, ProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["onboarding"])


@router.post("", response_model=ProfileOut)
def create_profile(payload: ProfileCreate) -> ProfileOut:
    profile = repos.create_profile(
        substance=payload.substance,
        days_sober=payload.days_sober,
        support_person=payload.support_person,
        mode=payload.mode,
    )
    return ProfileOut(**profile)


@router.get("/{profile_id}", response_model=ProfileOut)
def read_profile(profile_id: str) -> ProfileOut:
    profile = repos.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return ProfileOut(**profile)


@router.patch("/{profile_id}", response_model=ProfileOut)
def patch_profile(profile_id: str, payload: ProfileUpdate) -> ProfileOut:
    profile = repos.update_profile(
        profile_id,
        substance=payload.substance,
        days_sober=payload.days_sober,
        support_person=payload.support_person,
        mode=payload.mode,
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return ProfileOut(**profile)


@router.post("/demo/seed", response_model=ProfileOut)
def seed_demo() -> ProfileOut:
    return ProfileOut(**repos.seed_demo_profile())
