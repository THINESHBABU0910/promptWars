"""Saved plans (journal) for starred interventions and scripts."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import repos
from app.schemas import PlanCreate, PlanOut

router = APIRouter(prefix="/api/plans", tags=["plans"])


@router.post("", response_model=PlanOut)
def save_plan(payload: PlanCreate) -> PlanOut:
    if not repos.get_profile(payload.profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    row = repos.add_journal(payload.profile_id, payload.entry_type, payload.content)
    return PlanOut(**row)


@router.get("/{profile_id}", response_model=list[PlanOut])
def list_plans(profile_id: str) -> list[PlanOut]:
    if not repos.get_profile(profile_id):
        raise HTTPException(status_code=404, detail="Profile not found")
    return [PlanOut(**r) for r in repos.list_journal(profile_id)]
