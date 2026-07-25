"""Places proxy: static fallback, category routing, caching, and secret hygiene."""

from __future__ import annotations

import pytest

from app.services import places_svc


def _enable_maps(monkeypatch, key="test-key"):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", key)
    from app.config import get_settings

    get_settings.cache_clear()


def test_nearby_falls_back_without_key(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    res = client.get("/api/places/nearby?lat=13.08&lng=80.27&kind=hospital")
    assert res.status_code == 200
    data = res.json()
    assert data["source"] == "static"
    assert data["places"]
    assert data["map_available"] is False


def test_nearby_rejects_bad_kind(client):
    res = client.get("/api/places/nearby?lat=13.08&lng=80.27&kind=casino")
    assert res.status_code == 422


def test_nearby_rejects_out_of_range_coords(client):
    assert client.get("/api/places/nearby?lat=200&lng=80&kind=hospital").status_code == 422


def test_static_map_unavailable_without_key(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    res = client.get("/api/places/staticmap?lat=13.08&lng=80.27")
    assert res.status_code == 503


def test_recovery_categories_are_offered(client):
    """Rehab / counselling / support are the problem-statement categories."""
    res = client.get("/api/config")
    assert res.status_code == 200
    kinds = res.json()["place_kinds"]
    assert {"hospital", "rehab", "counselling", "support"}.issubset(set(kinds))
    # Risk venues are an internal Guardian signal, never a user-facing category.
    assert "risk" not in kinds


def test_static_fallback_uses_curated_helplines():
    facilities = places_svc.static_facilities()
    assert facilities
    assert all(f["phone"] for f in facilities)
    assert all(f["source"] == "static" for f in facilities)


def test_autocomplete_requires_min_length(client):
    assert client.get("/api/places/autocomplete?q=a").status_code == 422


def test_autocomplete_empty_without_key(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    res = client.get("/api/places/autocomplete?q=apollo")
    assert res.status_code == 200
    assert res.json()["suggestions"] == []


def test_geocode_404_without_key(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    assert client.get("/api/places/geocode?q=chennai").status_code == 404


@pytest.mark.anyio
async def test_recovery_kinds_use_text_search(monkeypatch):
    """Rehab has no Places type, so it must route to searchText, not searchNearby."""
    _enable_maps(monkeypatch)
    calls = {}

    async def fake_post(url, *, headers, payload):
        calls["url"] = url
        calls["payload"] = payload
        return {"places": []}

    monkeypatch.setattr(places_svc, "_post", fake_post)
    await places_svc.nearby(13.0, 80.0, kind="rehab")
    assert calls["url"].endswith("places:searchText")
    assert "textQuery" in calls["payload"]

    await places_svc.nearby(13.0, 80.0, kind="hospital")
    assert calls["url"].endswith("places:searchNearby")
    assert calls["payload"]["includedTypes"] == ["hospital"]


@pytest.mark.anyio
async def test_nearby_result_is_cached(monkeypatch):
    """Repeated lookups must not spend Maps quota during a demo."""
    _enable_maps(monkeypatch)
    hits = {"n": 0}

    async def fake_post(url, *, headers, payload):
        hits["n"] += 1
        return {
            "places": [
                {
                    "id": "abc",
                    "displayName": {"text": "City Hospital"},
                    "formattedAddress": "1 Main St",
                    "location": {"latitude": 13.001, "longitude": 80.001},
                }
            ]
        }

    monkeypatch.setattr(places_svc, "_post", fake_post)
    first = await places_svc.nearby(13.0, 80.0, kind="hospital")
    second = await places_svc.nearby(13.0, 80.0, kind="hospital")
    assert hits["n"] == 1
    assert first == second
    assert first["places"][0]["distance_m"] is not None


@pytest.mark.anyio
async def test_nearby_degrades_to_static_on_api_error(monkeypatch):
    _enable_maps(monkeypatch)

    async def boom(url, *, headers, payload):
        raise RuntimeError("upstream 400")

    monkeypatch.setattr(places_svc, "_post", boom)
    data = await places_svc.nearby(13.0, 80.0, kind="hospital")
    assert data["source"] == "static"
    assert data["places"]


@pytest.mark.anyio
async def test_risk_proximity_scores_closer_venues_higher(monkeypatch):
    _enable_maps(monkeypatch)

    async def near(url, *, headers, payload):
        return {
            "places": [
                {
                    "id": "bar1",
                    "displayName": {"text": "Corner Bar"},
                    "location": {"latitude": 13.0, "longitude": 80.0},
                }
            ]
        }

    monkeypatch.setattr(places_svc, "_post", near)
    score, venue = await places_svc.risk_proximity(13.0, 80.0)
    assert score == 1.0
    assert venue == "Corner Bar"


@pytest.mark.anyio
async def test_risk_proximity_zero_without_key(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    assert await places_svc.risk_proximity(13.0, 80.0) == (0.0, "")


def test_api_key_never_reaches_the_client(client, monkeypatch):
    """The key stays server-side so the strict CSP holds."""
    _enable_maps(monkeypatch, "SECRET-MAPS-KEY")
    body = client.get("/api/config").text
    assert "SECRET-MAPS-KEY" not in body
    assert client.get("/api/config").json()["maps_enabled"] is True


def test_haversine_matches_known_distance():
    # ~1.11 km per 0.01 degree of latitude.
    metres = places_svc.haversine_m(13.0, 80.0, 13.01, 80.0)
    assert 1100 < metres < 1120
