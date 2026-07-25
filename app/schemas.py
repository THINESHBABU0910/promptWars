"""Pydantic request and response models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Substance = Literal[
    "alcohol",
    "opioids",
    "stimulants",
    "cannabis",
    "tobacco",
    "multiple",
    "other",
]
Mode = Literal["self", "caregiver"]
ScriptScenario = Literal[
    "refuse_party",
    "call_sponsor",
    "tell_family",
    "brief_er",
]


class ProfileCreate(BaseModel):
    substance: Substance
    days_sober: int = Field(ge=0, le=36500)
    support_person: str = Field(min_length=1, max_length=80)
    mode: Mode = "self"

    @field_validator("support_person")
    @classmethod
    def strip_person(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("support_person cannot be empty")
        return cleaned


class ProfileUpdate(BaseModel):
    substance: Substance | None = None
    days_sober: int | None = Field(default=None, ge=0, le=36500)
    support_person: str | None = Field(default=None, min_length=1, max_length=80)
    mode: Mode | None = None


class ProfileOut(BaseModel):
    id: str
    substance: str
    days_sober: int
    support_person: str
    mode: str
    created_at: str
    updated_at: str


class SosRequest(BaseModel):
    profile_id: str
    intensity: int = Field(ge=1, le=5)
    note: str | None = Field(default=None, max_length=280)


class SosResponse(BaseModel):
    intervention: str
    breathing_seconds: int = 60
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)
    source: Literal["gemini", "fallback", "crisis"] = "gemini"
    urge_id: int | None = None


class ScriptRequest(BaseModel):
    profile_id: str
    scenario: ScriptScenario


class ScriptResponse(BaseModel):
    scenario: ScriptScenario
    script: str
    practice_prompt: str
    source: Literal["gemini", "fallback", "crisis"] = "gemini"
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)


class CaregiverDigestRequest(BaseModel):
    profile_id: str


class CaregiverDigestResponse(BaseModel):
    checklist: list[str]
    say: list[str]
    never_say: list[str]
    digest: str
    risk_level: Literal["low", "moderate", "elevated", "crisis"]
    source: Literal["gemini", "fallback", "crisis"] = "gemini"
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)


class LearnRequest(BaseModel):
    profile_id: str | None = None
    question: str = Field(min_length=3, max_length=500)


class LearnResponse(BaseModel):
    answer: str
    citations: list[dict[str, str]] = Field(default_factory=list)
    grounded: bool = True
    source: Literal["gemini", "fallback", "crisis"] = "gemini"
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)


class ScanResponse(BaseModel):
    risk_level: Literal["low", "moderate", "elevated", "unknown", "crisis"]
    summary: str
    guidance: list[str] = Field(default_factory=list)
    disclaimer: str
    source: Literal["gemini", "fallback", "crisis"] = "gemini"
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)


class JourneyResponse(BaseModel):
    profile: ProfileOut
    days_sober: int
    urge_summary: dict[str, Any]
    reflection: str
    source: Literal["gemini", "fallback"] = "fallback"


class HealthResponse(BaseModel):
    status: str
    app: str
    gemini_configured: bool
