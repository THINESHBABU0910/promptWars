"""M2 — Emergency script studio."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import ScriptRequest, ScriptResponse
from app.services.scripts_svc import generate_script

router = APIRouter(prefix="/api/scripts", tags=["scripts"])


@router.post("", response_model=ScriptResponse)
async def script_endpoint(payload: ScriptRequest) -> ScriptResponse:
    result = await generate_script(payload.profile_id, payload.scenario)
    if result.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Profile not found")
    return ScriptResponse(**result)
