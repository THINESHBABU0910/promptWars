"""M4 — Learn Hub."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import LearnRequest, LearnResponse
from app.services.learn_svc import answer_question, list_library

router = APIRouter(prefix="/api/learn", tags=["learn"])


@router.get("/topics")
async def list_topics() -> dict:
    return list_library()


@router.post("", response_model=LearnResponse)
async def learn_answer(payload: LearnRequest) -> LearnResponse:
    return LearnResponse(**await answer_question(payload.question))
