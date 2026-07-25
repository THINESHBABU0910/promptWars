"""Public runtime config so the frontend never hardcodes values or secrets."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings
from app.schemas import ClientConfigResponse
from app.services import places_svc
from app.services.gemini import load_fallbacks

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config", response_model=ClientConfigResponse)
async def client_config() -> ClientConfigResponse:
    settings = get_settings()
    return ClientConfigResponse(
        app=settings.app_name,
        version=settings.app_version,
        maps_enabled=settings.maps_enabled,
        default_lat=settings.default_lat,
        default_lng=settings.default_lng,
        default_region=settings.default_region,
        default_language=settings.default_language,
        places_radius_m=settings.places_radius_m,
        place_kinds=[k for k in places_svc.VALID_KINDS if k != "risk"],
        guardian_poll_seconds=settings.guardian_poll_seconds,
        guardian_ambient_seconds=settings.guardian_ambient_seconds,
        ai_rate_limit_per_minute=settings.rate_limit_ai_per_minute,
        read_rate_limit_per_minute=settings.rate_limit_read_per_minute,
        # Served from the curated bank so the page never hardcodes a number.
        helplines=load_fallbacks().get("helplines", []),
    )
