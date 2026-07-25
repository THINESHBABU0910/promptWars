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
    lat: float | None = None
    lng: float | None = None
    share_location: bool = False


class SosResponse(BaseModel):
    intervention: str
    breathing_seconds: int = 60
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)
    source: str = "gemini"
    urge_id: int | None = None


class IntentRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=500)
    current_route: str = "dashboard"


class IntentResponse(BaseModel):
    intent: str
    route: str
    slots: dict[str, Any] = Field(default_factory=dict)
    spoken_confirmation: str
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)
    message: str | None = None
    source: str = "fallback"


class LinkCodeCreate(BaseModel):
    profile_id: str


class LinkClaim(BaseModel):
    code: str = Field(min_length=4, max_length=12)
    caregiver_profile_id: str


class LinkOut(BaseModel):
    id: str
    recovery_profile_id: str
    caregiver_profile_id: str | None = None
    code: str
    status: str
    created_at: str
    claimed_at: str | None = None


class AlertOut(BaseModel):
    id: int
    recovery_profile_id: str
    caregiver_profile_id: str | None = None
    kind: str
    title: str
    body: str
    intensity: int | None = None
    lat_coarse: float | None = None
    lng_coarse: float | None = None
    read: int = 0
    created_at: str


class GuardianCheckRequest(BaseModel):
    profile_id: str
    lat: float | None = None
    lng: float | None = None


class GuardianCheckResponse(BaseModel):
    profile_id: str
    temporal: float
    spatial: float
    acoustic: float
    score: float
    needs_audio: bool
    nudge: str | None = None
    offer: str = "none"
    setting: str | None = None
    nearby_venue: str = ""
    lat_coarse: float | None = None
    lng_coarse: float | None = None
    source: str = "deterministic"
    simulated: bool = False


class PlaceOut(BaseModel):
    place_id: str = ""
    name: str
    kind: str
    address: str = ""
    phone: str = ""
    lat: float | None = None
    lng: float | None = None
    distance_m: float | None = None
    open_now: bool | None = None
    rating: float | None = None
    maps_uri: str = ""
    website: str = ""
    source: str = "static"


class NearbyResponse(BaseModel):
    places: list[PlaceOut] = Field(default_factory=list)
    source: str = "static"
    map_available: bool = False


class SuggestionOut(BaseModel):
    place_id: str = ""
    primary: str = ""
    secondary: str = ""
    text: str = ""


class AutocompleteResponse(BaseModel):
    suggestions: list[SuggestionOut] = Field(default_factory=list)
    source: str = "static"


class GeocodeResponse(BaseModel):
    address: str
    lat: float
    lng: float


class ClientConfigResponse(BaseModel):
    """Public, non-secret runtime config so the frontend hardcodes nothing."""

    app: str
    version: str
    maps_enabled: bool
    default_lat: float
    default_lng: float
    default_region: str
    default_language: str
    places_radius_m: int
    place_kinds: list[str] = Field(default_factory=list)
    guardian_poll_seconds: int
    guardian_ambient_seconds: int
    ai_rate_limit_per_minute: int
    read_rate_limit_per_minute: int
    helplines: list[dict[str, str]] = Field(default_factory=list)


class ScriptRequest(BaseModel):
    profile_id: str
    scenario: ScriptScenario


class ScriptResponse(BaseModel):
    scenario: ScriptScenario
    script: str
    practice_prompt: str
    source: str = "gemini"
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
    source: str = "gemini"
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
    source: str = "gemini"
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)


class ScanResponse(BaseModel):
    risk_level: Literal["low", "moderate", "elevated", "unknown", "crisis"]
    summary: str
    guidance: list[str] = Field(default_factory=list)
    disclaimer: str
    source: str = "gemini"
    crisis: bool = False
    helplines: list[dict[str, str]] = Field(default_factory=list)


class JourneyResponse(BaseModel):
    profile: ProfileOut
    days_sober: int
    urge_summary: dict[str, Any]
    urges: list[dict[str, Any]] = Field(default_factory=list)
    reflection: str
    source: str = "fallback"


class TranscribeResponse(BaseModel):
    text: str
    source: str = "fallback"


class PlanCreate(BaseModel):
    profile_id: str
    entry_type: Literal["intervention", "script", "note"] = "note"
    content: str = Field(min_length=1, max_length=2000)


class PlanOut(BaseModel):
    id: int
    profile_id: str
    entry_type: str
    content: str
    created_at: str


class HealthResponse(BaseModel):
    status: str
    app: str
    gemini_configured: bool
    providers: list[str] = Field(default_factory=list)
