"""Nearby help places, autocomplete, details, geocode, and static map proxy."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.schemas import (
    AutocompleteResponse,
    GeocodeResponse,
    NearbyResponse,
    PlaceOut,
    SuggestionOut,
)
from app.services import places_svc

router = APIRouter(prefix="/api/places", tags=["places"])

KIND_PATTERN = f"^({'|'.join(places_svc.VALID_KINDS)})$"


@router.get("/nearby", response_model=NearbyResponse)
async def nearby(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    kind: str = Query("hospital", pattern=KIND_PATTERN),
) -> NearbyResponse:
    data = await places_svc.nearby(lat, lng, kind=kind)
    return NearbyResponse(
        places=[PlaceOut(**p) for p in data.get("places", [])],
        source=data.get("source", "static"),
        map_available=bool(data.get("map_available")),
    )


@router.get("/autocomplete", response_model=AutocompleteResponse)
async def autocomplete(
    q: str = Query(..., min_length=2, max_length=120),
    lat: float | None = Query(None, ge=-90, le=90),
    lng: float | None = Query(None, ge=-180, le=180),
) -> AutocompleteResponse:
    data = await places_svc.autocomplete(q, lat=lat, lng=lng)
    return AutocompleteResponse(
        suggestions=[SuggestionOut(**s) for s in data.get("suggestions", [])],
        source=data.get("source", "static"),
    )


@router.get("/details/{place_id}", response_model=PlaceOut)
async def details(place_id: str) -> PlaceOut:
    data = await places_svc.place_details(place_id)
    if not data:
        raise HTTPException(status_code=404, detail="Place not found")
    return PlaceOut(**data)


@router.get("/geocode", response_model=GeocodeResponse)
async def geocode(q: str = Query(..., min_length=2, max_length=200)) -> GeocodeResponse:
    data = await places_svc.geocode(q)
    if not data or data.get("lat") is None:
        raise HTTPException(status_code=404, detail="Location not found")
    return GeocodeResponse(address=data["address"], lat=data["lat"], lng=data["lng"])


@router.get("/staticmap")
async def staticmap(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    zoom: int = Query(14, ge=3, le=19),
) -> Response:
    raw = await places_svc.static_map_bytes(lat, lng, zoom=zoom)
    if not raw:
        raise HTTPException(status_code=503, detail="Static map unavailable")
    # Cached upstream too; let the browser reuse it and save quota.
    return Response(
        content=raw,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=900"},
    )
