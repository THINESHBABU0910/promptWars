"""Caregiver alert feed — always demos without external push providers."""

from __future__ import annotations

from typing import Any

from app import repos


def notify_caregivers(
    recovery_profile_id: str,
    *,
    kind: str,
    title: str,
    body: str,
    intensity: int | None = None,
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    """Write an in-app alert. FCM can later sink from this same call site."""
    lat_coarse = round(lat, 3) if lat is not None else None
    lng_coarse = round(lng, 3) if lng is not None else None
    alert = repos.add_alert(
        recovery_profile_id,
        kind,
        title,
        body,
        intensity=intensity,
        lat_coarse=lat_coarse,
        lng_coarse=lng_coarse,
    )
    return alert


def list_for_caregiver(caregiver_profile_id: str) -> list[dict[str, Any]]:
    return repos.list_alerts_for_caregiver(caregiver_profile_id)


def list_for_recovery(recovery_profile_id: str) -> list[dict[str, Any]]:
    return repos.list_alerts_for_recovery(recovery_profile_id)
