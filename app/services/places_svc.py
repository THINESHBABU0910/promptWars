"""Google Maps Platform proxy: nearby, autocomplete, details, geocode.

The API key stays server-side so the strict CSP and browser origin stay clean.
Every outbound call is cached to protect the free-tier quota during a demo.
"""

from __future__ import annotations

import logging
from math import asin, cos, radians, sin, sqrt
from typing import Any

import httpx

from app.config import get_settings
from app.services.cache import cache_key, places_cache
from app.services.gemini import load_fallbacks

logger = logging.getLogger("steadyon.places")

PLACES_BASE = "https://places.googleapis.com/v1"
GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
STATIC_MAP_URL = "https://maps.googleapis.com/maps/api/staticmap"

# Categories backed by official Places API (New) Table A types.
KIND_TO_TYPES: dict[str, list[str]] = {
    "hospital": ["hospital"],
    "pharmacy": ["pharmacy", "drugstore"],
    "doctor": ["doctor"],
    "risk": ["bar", "liquor_store", "night_club"],
}

# Recovery-specific categories have no Places type, so they use Text Search.
KIND_TO_TEXT: dict[str, str] = {
    "rehab": "de-addiction and rehabilitation centre",
    "counselling": "addiction counselling and mental health clinic",
    "support": "Alcoholics Anonymous Narcotics Anonymous support group meeting",
}

VALID_KINDS = (*KIND_TO_TYPES, *KIND_TO_TEXT)

NEARBY_FIELD_MASK = (
    "places.id,places.displayName,places.formattedAddress,places.location,"
    "places.nationalPhoneNumber,places.internationalPhoneNumber,"
    "places.currentOpeningHours.openNow,places.rating,places.googleMapsUri"
)
DETAILS_FIELD_MASK = (
    "id,displayName,formattedAddress,location,nationalPhoneNumber,"
    "internationalPhoneNumber,currentOpeningHours.openNow,rating,googleMapsUri,websiteUri"
)


def static_facilities() -> list[dict[str, Any]]:
    """Offline fallback sourced from the curated helpline bank (not hardcoded here)."""
    helplines = load_fallbacks().get("helplines", [])
    return [
        {
            "place_id": f"helpline:{item['number']}",
            "name": item.get("name", "Helpline"),
            "kind": "helpline",
            "address": item.get("note", ""),
            "phone": item.get("number", ""),
            "lat": None,
            "lng": None,
            "distance_m": None,
            "open_now": None,
            "rating": None,
            "maps_uri": "",
            "source": "static",
        }
        for item in helplines
    ]


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_radius_m = 6371000.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * earth_radius_m * asin(sqrt(a))


def _headers(field_mask: str) -> dict[str, str]:
    settings = get_settings()
    return {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.google_maps_api_key.strip(),
        "X-Goog-FieldMask": field_mask,
    }


async def _post(url: str, *, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
    timeout = get_settings().http_timeout_seconds
    async with httpx.AsyncClient(timeout=timeout) as client:
        res = await client.post(url, headers=headers, json=payload)
        res.raise_for_status()
        return res.json()


def _normalize_place(
    raw: dict[str, Any], kind: str, origin: tuple[float, float] | None
) -> dict[str, Any]:
    loc = raw.get("location") or {}
    plat = loc.get("latitude")
    plng = loc.get("longitude")
    distance = None
    if origin and plat is not None and plng is not None:
        distance = round(haversine_m(origin[0], origin[1], float(plat), float(plng)))
    hours = raw.get("currentOpeningHours") or {}
    return {
        "place_id": raw.get("id", ""),
        "name": (raw.get("displayName") or {}).get("text") or "Place",
        "kind": kind,
        "address": raw.get("formattedAddress") or "",
        "phone": raw.get("nationalPhoneNumber") or raw.get("internationalPhoneNumber") or "",
        "lat": plat,
        "lng": plng,
        "distance_m": distance,
        "open_now": hours.get("openNow"),
        "rating": raw.get("rating"),
        "maps_uri": raw.get("googleMapsUri") or "",
        "source": "google",
    }


async def nearby(
    lat: float,
    lng: float,
    kind: str = "hospital",
    *,
    radius_m: int | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    if not settings.maps_enabled:
        return {"places": static_facilities(), "source": "static", "map_available": False}

    radius = radius_m or settings.places_radius_m
    # Round the cache key to ~110 m so small GPS jitter still hits cache.
    key = cache_key("places:nearby", f"{lat:.3f}", f"{lng:.3f}", kind, str(radius))
    cached = places_cache.get(key)
    if cached is not None:
        return cached

    circle = {"center": {"latitude": lat, "longitude": lng}, "radius": float(radius)}
    if kind in KIND_TO_TEXT:
        url = f"{PLACES_BASE}/places:searchText"
        payload: dict[str, Any] = {
            "textQuery": KIND_TO_TEXT[kind],
            "maxResultCount": 10,
            "languageCode": settings.default_language,
            "regionCode": settings.default_region,
            "locationBias": {"circle": circle},
        }
    else:
        url = f"{PLACES_BASE}/places:searchNearby"
        payload = {
            "includedTypes": KIND_TO_TYPES[kind],
            "maxResultCount": 10,
            "languageCode": settings.default_language,
            "regionCode": settings.default_region,
            "locationRestriction": {"circle": circle},
        }

    try:
        data = await _post(url, headers=_headers(NEARBY_FIELD_MASK), payload=payload)
    except Exception as exc:
        logger.warning("Places nearby[%s] failed: %s: %s", kind, type(exc).__name__, exc)
        return {"places": static_facilities(), "source": "static", "map_available": False}

    places = [_normalize_place(p, kind, (lat, lng)) for p in data.get("places") or []]
    places.sort(key=lambda x: x["distance_m"] if x["distance_m"] is not None else 10**9)
    result = {"places": places, "source": "google", "map_available": True}
    places_cache.set(key, result, settings.places_cache_ttl_seconds)
    return result


async def autocomplete(
    query: str,
    *,
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    """Place predictions for search boxes (caregiver planning, user search)."""
    settings = get_settings()
    cleaned = (query or "").strip()
    if not cleaned or not settings.maps_enabled:
        return {"suggestions": [], "source": "static" if cleaned else "empty"}

    key = cache_key("places:auto", cleaned.lower(), f"{lat or 0:.2f}", f"{lng or 0:.2f}")
    cached = places_cache.get(key)
    if cached is not None:
        return cached

    payload: dict[str, Any] = {
        "input": cleaned,
        "languageCode": settings.default_language,
        "regionCode": settings.default_region,
    }
    if lat is not None and lng is not None:
        payload["locationBias"] = {
            "circle": {
                "center": {"latitude": lat, "longitude": lng},
                "radius": float(settings.places_radius_m),
            }
        }
    try:
        timeout = settings.http_timeout_seconds
        async with httpx.AsyncClient(timeout=timeout) as client:
            res = await client.post(
                f"{PLACES_BASE}/places:autocomplete",
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": settings.google_maps_api_key.strip(),
                },
                json=payload,
            )
            res.raise_for_status()
            data = res.json()
    except Exception as exc:
        logger.warning("Places autocomplete failed: %s: %s", type(exc).__name__, exc)
        return {"suggestions": [], "source": "static"}

    suggestions = []
    for item in data.get("suggestions") or []:
        pred = item.get("placePrediction") or {}
        if not pred:
            continue
        suggestions.append(
            {
                "place_id": pred.get("placeId", ""),
                "primary": (pred.get("structuredFormat") or {}).get("mainText", {}).get("text", ""),
                "secondary": (pred.get("structuredFormat") or {})
                .get("secondaryText", {})
                .get("text", ""),
                "text": (pred.get("text") or {}).get("text", ""),
            }
        )
    result = {"suggestions": suggestions[:8], "source": "google"}
    places_cache.set(key, result, settings.autocomplete_cache_ttl_seconds)
    return result


async def place_details(place_id: str) -> dict[str, Any] | None:
    settings = get_settings()
    if not settings.maps_enabled or not place_id:
        return None

    key = cache_key("places:details", place_id)
    cached = places_cache.get(key)
    if cached is not None:
        return cached

    try:
        timeout = settings.http_timeout_seconds
        async with httpx.AsyncClient(timeout=timeout) as client:
            res = await client.get(
                f"{PLACES_BASE}/places/{place_id}",
                headers=_headers(DETAILS_FIELD_MASK),
                params={"languageCode": settings.default_language},
            )
            res.raise_for_status()
            data = res.json()
    except Exception as exc:
        logger.warning("Place details failed: %s: %s", type(exc).__name__, exc)
        return None

    result = _normalize_place(data, "place", None)
    result["website"] = data.get("websiteUri", "")
    places_cache.set(key, result, settings.places_cache_ttl_seconds)
    return result


async def geocode(query: str) -> dict[str, Any] | None:
    """Resolve a typed address to coordinates (caregiver 'check near their home')."""
    settings = get_settings()
    cleaned = (query or "").strip()
    if not cleaned or not settings.maps_enabled:
        return None

    key = cache_key("places:geocode", cleaned.lower())
    cached = places_cache.get(key)
    if cached is not None:
        return cached

    try:
        timeout = settings.http_timeout_seconds
        async with httpx.AsyncClient(timeout=timeout) as client:
            res = await client.get(
                GEOCODE_URL,
                params={
                    "address": cleaned,
                    "region": settings.default_region,
                    "language": settings.default_language,
                    "key": settings.google_maps_api_key.strip(),
                },
            )
            res.raise_for_status()
            data = res.json()
    except Exception as exc:
        logger.warning("Geocode failed: %s: %s", type(exc).__name__, exc)
        return None

    results = data.get("results") or []
    if not results:
        return None
    top = results[0]
    loc = (top.get("geometry") or {}).get("location") or {}
    result = {
        "address": top.get("formatted_address", cleaned),
        "lat": loc.get("lat"),
        "lng": loc.get("lng"),
    }
    places_cache.set(key, result, settings.places_cache_ttl_seconds)
    return result


async def risk_proximity(lat: float, lng: float) -> tuple[float, str]:
    """0..1 spatial risk from proximity to bars/liquor stores, plus a label."""
    settings = get_settings()
    if not settings.maps_enabled:
        return 0.0, ""
    data = await nearby(lat, lng, kind="risk", radius_m=settings.risk_radius_m)
    if data.get("source") != "google" or not data.get("places"):
        return 0.0, ""

    top = data["places"][0]
    nearest = top.get("distance_m")
    if nearest is None:
        return 0.0, ""

    near_band = 100.0
    far_band = float(settings.risk_radius_m)
    if nearest <= near_band:
        return 1.0, top.get("name", "")
    if nearest >= far_band:
        return 0.0, ""
    score = 1.0 - (nearest - near_band) / (far_band - near_band)
    return round(max(0.0, min(1.0, score)), 4), top.get("name", "")


async def static_map_bytes(lat: float, lng: float, *, zoom: int = 14) -> bytes | None:
    settings = get_settings()
    if not settings.maps_enabled:
        return None

    key = cache_key("places:map", f"{lat:.3f}", f"{lng:.3f}", str(zoom))
    cached = places_cache.get(key)
    if cached is not None:
        return cached

    params = {
        "center": f"{lat},{lng}",
        "zoom": str(zoom),
        "size": "640x360",
        "scale": "2",
        "markers": f"color:0x0f766e|{lat},{lng}",
        "key": settings.google_maps_api_key.strip(),
    }
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            res = await client.get(STATIC_MAP_URL, params=params)
            if res.status_code == 200 and res.content:
                places_cache.set(key, res.content, settings.places_cache_ttl_seconds)
                return res.content
            logger.warning("Static map HTTP %s", res.status_code)
    except Exception as exc:
        logger.warning("Static map failed: %s: %s", type(exc).__name__, exc)
    return None
