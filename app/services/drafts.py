"""Pydantic draft models for Gemini structured output (all fields required)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ScriptDraft(BaseModel):
    script: str = Field(description="3-6 spoken sentences the user can say aloud")
    practice_prompt: str = Field(description="One short rehearsal instruction")


class CaregiverDraft(BaseModel):
    digest: str = Field(description="3-5 sentences for the caregiver")
    risk_level: Literal["low", "moderate", "elevated"]


class LearnDraft(BaseModel):
    answer: str = Field(description="Answer grounded only in provided passages")
    citation_ids: list[str] = Field(description="Passage ids actually used")


class ScanDraft(BaseModel):
    risk_level: Literal["low", "moderate", "elevated", "unknown"]
    summary: str = Field(description="2-4 sentence safety summary")
    guidance: list[str] = Field(description="3-5 short action strings")


class SosDraft(BaseModel):
    intervention: str = Field(description="90-140 word grounding intervention")


class JourneyDraft(BaseModel):
    reflection: str = Field(description="3-sentence weekly reflection")


class TranscribeDraft(BaseModel):
    text: str = Field(description="Verbatim transcript of the spoken audio")


class IntentSlots(BaseModel):
    intensity: int | None = Field(default=None, description="Urge intensity 1-5 if mentioned")
    scenario: str | None = Field(default=None, description="Script scenario key if mentioned")
    question: str | None = Field(
        default=None, description="Learn question if intent is answer_question"
    )
    substance: str | None = Field(default=None, description="Substance if onboarding")
    days_sober: int | None = Field(default=None, description="Days sober if onboarding")
    support_person: str | None = Field(default=None, description="Support person if onboarding")
    place_kind: (
        Literal["hospital", "rehab", "counselling", "support", "pharmacy", "doctor"] | None
    ) = Field(default=None, description="Category of nearby help requested")
    place_query: str | None = Field(
        default=None, description="Named place the user asked to find, if any"
    )


class IntentDraft(BaseModel):
    intent: Literal[
        "open_sos",
        "navigate",
        "answer_question",
        "read_again",
        "call_support",
        "log_urge",
        "save_plan",
        "find_help_nearby",
        "start_breathing",
        "what_can_i_say",
        "stop",
        "unknown",
    ]
    route: Literal[
        "dashboard",
        "sos",
        "scripts",
        "learn",
        "scan",
        "journey",
        "plans",
        "safeplaces",
        "guardian",
        "caregiver",
        "onboarding",
        "alerts",
        "link",
        "none",
    ]
    slots: IntentSlots = Field(default_factory=IntentSlots)
    spoken_confirmation: str = Field(description="One short sentence confirming the action")


class AmbientDraft(BaseModel):
    setting: Literal["quiet", "social_venue", "argument", "outdoors", "unknown"]
    confidence: Literal["low", "medium", "high"]


class NudgeDraft(BaseModel):
    nudge: str = Field(
        description="One spoken sentence describing context, never diagnosing the person"
    )
    offer: Literal["exit_script", "breathing", "call_support", "none"]
