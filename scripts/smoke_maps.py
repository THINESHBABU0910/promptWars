"""Live smoke test for the Google Maps Platform integration.

Run: python scripts/smoke_maps.py
Verifies Places (New) nearby + autocomplete, Geocoding, and Static Maps, and
reports which APIs still need enabling in the Cloud console.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.services import places_svc  # noqa: E402


async def main() -> int:
    settings = get_settings()
    if not settings.maps_enabled:
        print("GOOGLE_MAPS_API_KEY is not set — app runs in static fallback mode.")
        return 1

    lat, lng = settings.default_lat, settings.default_lng
    failures = 0

    for kind in places_svc.VALID_KINDS:
        data = await places_svc.nearby(lat, lng, kind=kind)
        ok = data["source"] == "google"
        failures += 0 if ok else 1
        top = data["places"][0]["name"] if data["places"] else "-"
        print(f"nearby[{kind}]: source={data['source']} count={len(data['places'])} top={top}")

    auto = await places_svc.autocomplete("apollo hospital", lat=lat, lng=lng)
    print(f"autocomplete: source={auto['source']} count={len(auto['suggestions'])}")
    failures += 0 if auto["source"] == "google" else 1

    if auto["suggestions"]:
        details = await places_svc.place_details(auto["suggestions"][0]["place_id"])
        print(f"details: {details['name'] if details else 'FAILED'}")
        failures += 0 if details else 1

    geo = await places_svc.geocode("Chennai Central")
    print(f"geocode: {geo}")
    failures += 0 if geo else 1

    png = await places_svc.static_map_bytes(lat, lng)
    print(f"staticmap: {len(png) if png else 0} bytes")
    failures += 0 if png else 1

    risk, venue = await places_svc.risk_proximity(lat, lng)
    print(f"risk_proximity: score={risk} venue={venue!r}")

    print("\nRESULT:", "ALL OK" if failures == 0 else f"{failures} check(s) failed")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
