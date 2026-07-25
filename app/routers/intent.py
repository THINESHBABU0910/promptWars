"""Voice intent classification endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import IntentRequest, IntentResponse
from app.services.intent_svc import classify_intent

router = APIRouter(prefix="/api/intent", tags=["intent"])


@router.post("", response_model=IntentResponse)
async def intent(payload: IntentRequest) -> IntentResponse:
    result = await classify_intent(payload.transcript, current_route=payload.current_route)
    return IntentResponse(**result)
