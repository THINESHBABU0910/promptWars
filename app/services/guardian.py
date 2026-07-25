"""Guardian Mode — deterministic risk fusion + narrow AI perception/phrasing."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app import repos
from app.config import get_settings
from app.services import places_svc
from app.services.drafts import AmbientDraft, NudgeDraft
from app.services.gemini import get_gemini, load_fallbacks
from app.services.grounding import validate_plain_text
from app.services.notify import notify_caregivers
from app.services.providers.chain import get_chain


def temporal_score(by_hour: dict[Any, Any], *, hour: int | None = None) -> float:
    """Score 0..1 from how often urges historically hit this hour."""
    if hour is None:
        hour = datetime.now(UTC).hour
    if not by_hour:
        return 0.15  # mild baseline so Guardian can still demo
    counts = {int(k): int(v) for k, v in by_hour.items()}
    total = sum(counts.values()) or 1
    peak = max(counts.values()) if counts else 1
    this = counts.get(hour, 0)
    # Blend share-of-total with peak-normalized count.
    share = this / total
    peak_norm = this / peak if peak else 0.0
    return max(0.0, min(1.0, 0.55 * peak_norm + 0.45 * min(1.0, share * 4)))


def fuse(
    temporal: float,
    spatial: float,
    acoustic: float = 0.0,
) -> float:
    """Weighted arithmetic — not AI. Cannot hallucinate."""
    settings = get_settings()
    t = max(0.0, min(1.0, temporal))
    s = max(0.0, min(1.0, spatial))
    a = max(0.0, min(1.0, acoustic))
    return round(
        settings.guardian_temporal_weight * t
        + settings.guardian_spatial_weight * s
        + settings.guardian_acoustic_weight * a,
        4,
    )


def acoustic_from_setting(setting: str, confidence: str) -> float:
    base = {
        "quiet": 0.1,
        "outdoors": 0.25,
        "unknown": 0.2,
        "social_venue": 0.85,
        "argument": 0.9,
    }.get(setting, 0.2)
    conf_mul = {"low": 0.6, "medium": 0.85, "high": 1.0}.get(confidence, 0.7)
    return round(base * conf_mul, 4)


async def check_risk(
    profile_id: str,
    *,
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    profile = repos.get_profile(profile_id)
    if not profile:
        return {"error": "not_found"}

    settings = get_settings()
    summary = repos.urge_summary(profile_id, days=settings.guardian_history_days)
    temporal = temporal_score(summary.get("by_hour") or {})
    spatial = 0.0
    venue = ""
    if lat is not None and lng is not None:
        spatial, venue = await places_svc.risk_proximity(lat, lng)

    # Pre-audio score uses acoustic=0 so gate is temporal+spatial only.
    pre = fuse(temporal, spatial, 0.0)
    # Renormalize so the audio gate compares fairly without the acoustic term.
    weight_sum = settings.guardian_temporal_weight + settings.guardian_spatial_weight
    pre_gate = (
        settings.guardian_temporal_weight * temporal + settings.guardian_spatial_weight * spatial
    ) / (weight_sum or 1.0)
    needs_audio = pre_gate >= settings.guardian_audio_gate

    lat_coarse = round(lat, 3) if lat is not None else None
    lng_coarse = round(lng, 3) if lng is not None else None

    return {
        "profile_id": profile_id,
        "temporal": temporal,
        "spatial": spatial,
        "acoustic": 0.0,
        "score": pre,
        "needs_audio": needs_audio,
        "nudge": None,
        "offer": "none",
        "setting": None,
        "nearby_venue": venue,
        "lat_coarse": lat_coarse,
        "lng_coarse": lng_coarse,
        "source": "deterministic",
    }


async def process_ambient(
    profile_id: str,
    *,
    audio_bytes: bytes,
    mime_type: str,
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    profile = repos.get_profile(profile_id)
    if not profile:
        return {"error": "not_found"}

    settings = get_settings()
    base = await check_risk(profile_id, lat=lat, lng=lng)
    if base.get("error"):
        return base

    prompt = (
        "Classify the ambient environment from this short audio clip. "
        "Describe CONTEXT only — never diagnose a person or claim intoxication. "
        "Choose setting from: quiet, social_venue, argument, outdoors, unknown."
    )
    draft, source = await get_chain().generate_audio_structured(
        prompt,
        AmbientDraft,
        audio_bytes=audio_bytes,
        mime_type=mime_type,
    )
    # Audio bytes are never persisted — only the enum label continues.
    setting = draft.setting if draft else "unknown"
    confidence = draft.confidence if draft else "low"
    acoustic = acoustic_from_setting(setting, confidence)
    score = fuse(base["temporal"], base["spatial"], acoustic)

    nudge_text = None
    offer = "none"
    if score >= settings.guardian_nudge_threshold:
        nudge_text, offer, nsource = await _compose_nudge(
            temporal=base["temporal"],
            spatial=base["spatial"],
            setting=setting,
            score=score,
        )
        source = nsource if nsource != "fallback" else source

    lat_coarse = round(lat, 3) if lat is not None else None
    lng_coarse = round(lng, 3) if lng is not None else None
    repos.add_guardian_event(
        profile_id,
        score=score,
        temporal=base["temporal"],
        spatial=base["spatial"],
        acoustic=acoustic,
        setting=setting,
        lat_coarse=lat_coarse,
        lng_coarse=lng_coarse,
        nudged=bool(nudge_text),
    )

    if score >= settings.guardian_caregiver_threshold:
        notify_caregivers(
            profile_id,
            kind="guardian",
            title="Guardian pre-relapse warning",
            body=(
                "Elevated context risk detected "
                f"(score {score:.2f}). Setting: {setting}. "
                "Check in with calm support — do not confront."
            ),
            intensity=4 if score < 0.9 else 5,
            lat=lat,
            lng=lng,
        )

    return {
        "profile_id": profile_id,
        "temporal": base["temporal"],
        "spatial": base["spatial"],
        "acoustic": acoustic,
        "score": score,
        "needs_audio": False,
        "nudge": nudge_text,
        "offer": offer,
        "setting": setting,
        "nearby_venue": base.get("nearby_venue", ""),
        "lat_coarse": lat_coarse,
        "lng_coarse": lng_coarse,
        "source": source,
    }


async def simulate_high_risk(profile_id: str) -> dict[str, Any]:
    """A drill: run the real fusion and phrasing against scripted high signals.

    Guardian is designed to stay silent, so a healthy user may never see it act.
    This shows exactly what would happen without waiting for a genuine risk
    window. It notifies nobody and stores nothing.
    """
    profile = repos.get_profile(profile_id)
    if not profile:
        return {"error": "not_found"}

    temporal, spatial = 0.82, 0.78
    setting, confidence = "social_venue", "high"
    acoustic = acoustic_from_setting(setting, confidence)
    score = fuse(temporal, spatial, acoustic)

    nudge_text, offer, source = await _compose_nudge(
        temporal=temporal,
        spatial=spatial,
        setting=setting,
        score=score,
    )

    return {
        "profile_id": profile_id,
        "temporal": temporal,
        "spatial": spatial,
        "acoustic": acoustic,
        "score": score,
        "needs_audio": False,
        "nudge": nudge_text,
        "offer": offer,
        "setting": setting,
        "nearby_venue": "a bar (simulated)",
        "lat_coarse": None,
        "lng_coarse": None,
        "source": source,
        "simulated": True,
    }


def explain(result: dict[str, Any]) -> dict[str, Any]:
    """Thresholds the UI needs so 'no nudge' reads as reassurance, not a fault."""
    settings = get_settings()
    return {
        "nudge_threshold": settings.guardian_nudge_threshold,
        "audio_gate": settings.guardian_audio_gate,
        "caregiver_threshold": settings.guardian_caregiver_threshold,
        "weights": {
            "temporal": settings.guardian_temporal_weight,
            "spatial": settings.guardian_spatial_weight,
            "acoustic": settings.guardian_acoustic_weight,
        },
    }


async def _compose_nudge(
    *,
    temporal: float,
    spatial: float,
    setting: str,
    score: float,
) -> tuple[str, str, str]:
    fallbacks = load_fallbacks()
    bank = fallbacks.get("guardian", {})
    template = bank.get(
        "nudge",
        "This looks like a higher-risk moment based on time and place. Want your exit script ready?",
    )
    prompt = (
        "Write ONE short spoken sentence for a recovery app Guardian Mode.\n"
        "Rules: describe CONTEXT only (time, place, ambient setting). "
        "Never say the person is intoxicated, relapsed, or diagnosed. "
        "Never invent phone numbers or dosages. Offer help gently.\n"
        f"Signals: temporal={temporal:.2f}, spatial={spatial:.2f}, "
        f"setting={setting}, score={score:.2f}."
    )
    draft, source = await get_gemini().generate_structured(
        prompt,
        NudgeDraft,
        cache_namespace=f"guardian-nudge:{setting}:{round(score, 1)}",
        temperature=0.3,
    )
    if draft and validate_plain_text(draft.nudge):
        return draft.nudge.strip(), draft.offer, source
    return template, "exit_script", "fallback"
