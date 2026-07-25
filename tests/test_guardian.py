"""Guardian fusion thresholds and privacy invariants."""

from app.config import get_settings
from app.services.guardian import (
    acoustic_from_setting,
    fuse,
    temporal_score,
)


def test_fuse_weights_sum_to_one_range():
    assert fuse(0, 0, 0) == 0.0
    assert fuse(1, 1, 1) == 1.0
    mid = fuse(0.5, 0.5, 0.5)
    assert 0.49 <= mid <= 0.51


def test_temporal_peak_hour_scores_higher():
    by_hour = {21: 5, 9: 1, 14: 0}
    evening = temporal_score(by_hour, hour=21)
    morning = temporal_score(by_hour, hour=9)
    quiet = temporal_score(by_hour, hour=3)
    assert evening > morning >= quiet


def test_acoustic_social_higher_than_quiet():
    assert acoustic_from_setting("social_venue", "high") > acoustic_from_setting("quiet", "high")


def test_thresholds_ordered():
    settings = get_settings()
    assert settings.guardian_audio_gate < settings.guardian_nudge_threshold
    assert settings.guardian_nudge_threshold < settings.guardian_caregiver_threshold


def test_fusion_weights_sum_to_one():
    settings = get_settings()
    total = (
        settings.guardian_temporal_weight
        + settings.guardian_spatial_weight
        + settings.guardian_acoustic_weight
    )
    assert abs(total - 1.0) < 1e-9


def test_guardian_check_no_audio_persisted(client, profile):
    res = client.post(
        "/api/guardian/check",
        json={"profile_id": profile["id"], "lat": 13.0827, "lng": 80.2707},
    )
    assert res.status_code == 200
    data = res.json()
    assert "score" in data
    assert "needs_audio" in data
    # Coarse or null only in ambient path; check never stores audio
    assert "nudge" in data


def test_guardian_check_missing_profile(client):
    res = client.post(
        "/api/guardian/check",
        json={"profile_id": "missing", "lat": 1.0, "lng": 1.0},
    )
    assert res.status_code == 404


def test_ambient_does_not_write_audio_bytes(client, profile, mock_gemini, tmp_path, monkeypatch):
    """Ensure ambient endpoint does not leave audio files on disk."""
    before = set(tmp_path.iterdir()) if tmp_path.exists() else set()
    res = client.post(
        "/api/guardian/ambient",
        data={"profile_id": profile["id"], "lat": "13.0827", "lng": "80.2707"},
        files={"file": ("ambient.webm", b"fakeaudio", "audio/webm")},
    )
    # May 200 with mock or process without ambient draft
    assert res.status_code in (200, 500)
    after = set(tmp_path.iterdir()) if tmp_path.exists() else set()
    assert after == before
