"""Guardian is designed to stay silent, so it needs a way to prove it works."""

from __future__ import annotations

from app import repos
from app.config import get_settings


def test_drill_produces_a_nudge(client, profile):
    res = client.post("/api/guardian/drill", json={"profile_id": profile["id"]})
    assert res.status_code == 200
    body = res.json()
    assert body["simulated"] is True
    assert body["nudge"], "a drill with no nudge teaches nothing"
    assert body["score"] >= get_settings().guardian_nudge_threshold


def test_drill_alerts_nobody_and_stores_nothing(client, profile, _clean_db):
    before_events = len(repos.list_guardian_events(profile["id"]))
    before_alerts = len(repos.list_alerts_for_caregiver(profile["id"]))

    client.post("/api/guardian/drill", json={"profile_id": profile["id"]})

    assert len(repos.list_guardian_events(profile["id"])) == before_events
    assert len(repos.list_alerts_for_caregiver(profile["id"])) == before_alerts


def test_drill_rejects_unknown_profile(client):
    res = client.post("/api/guardian/drill", json={"profile_id": "does-not-exist"})
    assert res.status_code == 404


def test_thresholds_endpoint_explains_the_score(client):
    body = client.get("/api/guardian/thresholds").json()
    assert 0 < body["nudge_threshold"] <= 1
    assert 0 < body["audio_gate"] <= 1
    weights = body["weights"]
    assert set(weights) == {"temporal", "spatial", "acoustic"}
    assert abs(sum(weights.values()) - 1.0) < 0.01, "weights should form a mean"


def test_drill_nudge_never_diagnoses(client, profile):
    """The drill uses the real phrasing path, so grounding rules still apply."""
    body = client.post("/api/guardian/drill", json={"profile_id": profile["id"]}).json()
    lowered = body["nudge"].lower()
    for banned in ("you are drunk", "you relapsed", "you have a disorder", "intoxicated"):
        assert banned not in lowered
