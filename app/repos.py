"""Parameterized SQLite repository functions."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from app.db import connect


def _now() -> str:
    return datetime.now(UTC).isoformat()


def create_profile(
    substance: str,
    days_sober: int,
    support_person: str,
    mode: str = "self",
) -> dict[str, Any]:
    profile_id = str(uuid4())
    now = _now()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO profiles (id, substance, days_sober, support_person, mode, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (profile_id, substance, days_sober, support_person, mode, now, now),
        )
    return get_profile(profile_id)  # type: ignore[return-value]


def get_profile(profile_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM profiles WHERE id = ?",
            (profile_id,),
        ).fetchone()
        return dict(row) if row else None


def update_profile(
    profile_id: str,
    *,
    substance: str | None = None,
    days_sober: int | None = None,
    support_person: str | None = None,
    mode: str | None = None,
) -> dict[str, Any] | None:
    existing = get_profile(profile_id)
    if not existing:
        return None
    with connect() as conn:
        conn.execute(
            """
            UPDATE profiles
            SET substance = ?, days_sober = ?, support_person = ?, mode = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                substance if substance is not None else existing["substance"],
                days_sober if days_sober is not None else existing["days_sober"],
                support_person if support_person is not None else existing["support_person"],
                mode if mode is not None else existing["mode"],
                _now(),
                profile_id,
            ),
        )
    return get_profile(profile_id)


def log_urge(profile_id: str, intensity: int, note: str | None = None) -> dict[str, Any]:
    now = _now()
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO urge_log (profile_id, intensity, note, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (profile_id, intensity, note, now),
        )
        urge_id = cur.lastrowid
        row = conn.execute("SELECT * FROM urge_log WHERE id = ?", (urge_id,)).fetchone()
        return dict(row)


def list_urges(profile_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM urge_log
            WHERE profile_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (profile_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def urge_summary(profile_id: str, days: int = 7) -> dict[str, Any]:
    # Compare in Python against ISO timestamps (SQLite datetime() string form differs).
    cutoff = datetime.now(UTC).timestamp() - (days * 86400)
    with connect() as conn:
        all_rows = conn.execute(
            """
            SELECT intensity, created_at FROM urge_log
            WHERE profile_id = ?
            ORDER BY created_at DESC
            """,
            (profile_id,),
        ).fetchall()
    rows = []
    for r in all_rows:
        try:
            ts = datetime.fromisoformat(str(r["created_at"])).timestamp()
        except ValueError:
            continue
        if ts >= cutoff:
            rows.append(r)
    intensities = [int(r["intensity"]) for r in rows]
    by_hour: dict[int, int] = {}
    for r in rows:
        try:
            hour = int(str(r["created_at"])[11:13])
        except (ValueError, IndexError):
            continue
        by_hour[hour] = by_hour.get(hour, 0) + 1
    avg = round(sum(intensities) / len(intensities), 2) if intensities else 0.0
    return {
        "count": len(intensities),
        "average_intensity": avg,
        "max_intensity": max(intensities) if intensities else 0,
        "by_hour": by_hour,
        "recent": [dict(r) for r in rows[:10]],
    }


def get_cached_response(cache_key: str, ttl_seconds: int | None = None) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT response_json, created_at FROM response_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if not row:
            return None
        if ttl_seconds is not None:
            try:
                created = datetime.fromisoformat(str(row["created_at"]))
            except ValueError:
                return None
            if (datetime.now(UTC) - created).total_seconds() > ttl_seconds:
                return None
        return json.loads(row["response_json"])


def purge_expired_cache(ttl_seconds: int) -> int:
    cutoff = (datetime.now(UTC) - timedelta(seconds=ttl_seconds)).isoformat()
    with connect() as conn:
        cur = conn.execute("DELETE FROM response_cache WHERE created_at < ?", (cutoff,))
        return cur.rowcount or 0


def set_cached_response(cache_key: str, payload: dict[str, Any]) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO response_cache (cache_key, response_json, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                response_json = excluded.response_json,
                created_at = excluded.created_at
            """,
            (cache_key, json.dumps(payload), _now()),
        )


def add_journal(profile_id: str, entry_type: str, content: str) -> dict[str, Any]:
    now = _now()
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO journal (profile_id, entry_type, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (profile_id, entry_type, content, now),
        )
        entry_id = cur.lastrowid
        row = conn.execute("SELECT * FROM journal WHERE id = ?", (entry_id,)).fetchone()
        return dict(row)


def list_journal(profile_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM journal
            WHERE profile_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (profile_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def create_link_code(recovery_profile_id: str) -> dict[str, Any]:
    import secrets
    import string

    alphabet = string.ascii_uppercase + string.digits
    # Uppercase only — claim path normalizes with .upper()
    code = "".join(secrets.choice(alphabet) for _ in range(6)).upper()
    link_id = str(uuid4())
    now = _now()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO links (id, recovery_profile_id, caregiver_profile_id, code, status, created_at, claimed_at)
            VALUES (?, ?, NULL, ?, 'pending', ?, NULL)
            """,
            (link_id, recovery_profile_id, code, now),
        )
        row = conn.execute("SELECT * FROM links WHERE id = ?", (link_id,)).fetchone()
        return dict(row)


def claim_link_code(code: str, caregiver_profile_id: str) -> dict[str, Any] | None:
    now = _now()
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM links WHERE code = ? AND status = 'pending'",
            (code.strip().upper(),),
        ).fetchone()
        if not row:
            return None
        conn.execute(
            """
            UPDATE links
            SET caregiver_profile_id = ?, status = 'active', claimed_at = ?
            WHERE id = ?
            """,
            (caregiver_profile_id, now, row["id"]),
        )
        updated = conn.execute("SELECT * FROM links WHERE id = ?", (row["id"],)).fetchone()
        return dict(updated)


def get_link_for_recovery(recovery_profile_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM links
            WHERE recovery_profile_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (recovery_profile_id,),
        ).fetchone()
        return dict(row) if row else None


def get_link_for_caregiver(caregiver_profile_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM links
            WHERE caregiver_profile_id = ? AND status = 'active'
            ORDER BY claimed_at DESC
            LIMIT 1
            """,
            (caregiver_profile_id,),
        ).fetchone()
        return dict(row) if row else None


def add_alert(
    recovery_profile_id: str,
    kind: str,
    title: str,
    body: str,
    *,
    caregiver_profile_id: str | None = None,
    intensity: int | None = None,
    lat_coarse: float | None = None,
    lng_coarse: float | None = None,
) -> dict[str, Any]:
    now = _now()
    if caregiver_profile_id is None:
        link = get_link_for_recovery(recovery_profile_id)
        if link and link.get("status") == "active":
            caregiver_profile_id = link.get("caregiver_profile_id")
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO alerts (
                recovery_profile_id, caregiver_profile_id, kind, title, body,
                intensity, lat_coarse, lng_coarse, read, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                recovery_profile_id,
                caregiver_profile_id,
                kind,
                title,
                body,
                intensity,
                lat_coarse,
                lng_coarse,
                now,
            ),
        )
        alert_id = cur.lastrowid
        row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        return dict(row)


def list_alerts_for_caregiver(caregiver_profile_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM alerts
            WHERE caregiver_profile_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (caregiver_profile_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def list_alerts_for_recovery(recovery_profile_id: str, limit: int = 50) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM alerts
            WHERE recovery_profile_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (recovery_profile_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def add_guardian_event(
    profile_id: str,
    *,
    score: float,
    temporal: float,
    spatial: float,
    acoustic: float,
    setting: str | None,
    lat_coarse: float | None,
    lng_coarse: float | None,
    nudged: bool,
) -> dict[str, Any]:
    now = _now()
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO guardian_events (
                profile_id, score, temporal, spatial, acoustic, setting,
                lat_coarse, lng_coarse, nudged, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                profile_id,
                score,
                temporal,
                spatial,
                acoustic,
                setting,
                lat_coarse,
                lng_coarse,
                1 if nudged else 0,
                now,
            ),
        )
        event_id = cur.lastrowid
        row = conn.execute("SELECT * FROM guardian_events WHERE id = ?", (event_id,)).fetchone()
        return dict(row)


def list_guardian_events(profile_id: str, limit: int = 20) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM guardian_events
            WHERE profile_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (profile_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def log_urge_at(
    profile_id: str,
    intensity: int,
    note: str | None,
    created_at: str,
) -> dict[str, Any]:
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO urge_log (profile_id, intensity, note, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (profile_id, intensity, note, created_at),
        )
        urge_id = cur.lastrowid
        row = conn.execute("SELECT * FROM urge_log WHERE id = ?", (urge_id,)).fetchone()
        return dict(row)


def seed_demo_profile() -> dict[str, Any]:
    """Rich demo: recovery user, linked caregiver, urges, SOS + Guardian alerts."""
    with connect() as conn:
        existing = conn.execute(
            "SELECT * FROM profiles WHERE support_person = ?",
            ("Demo Sponsor Priya",),
        ).fetchone()
        if existing:
            recovery = dict(existing)
            link = get_link_for_recovery(recovery["id"])
            if link and link.get("status") == "active":
                return recovery
            # Upgrade a pre-v3 demo profile with link + caregiver + sample alerts.
            caregiver = create_profile(
                substance="alcohol",
                days_sober=0,
                support_person="Linked to Demo User",
                mode="caregiver",
            )
            fresh = create_link_code(recovery["id"])
            claim_link_code(fresh["code"], caregiver["id"])
            add_alert(
                recovery["id"],
                "sos",
                "SOS activated",
                "Intensity 5 grounding started. Person asked for support.",
                caregiver_profile_id=caregiver["id"],
                intensity=5,
            )
            add_alert(
                recovery["id"],
                "guardian",
                "Guardian pre-relapse warning",
                "Elevated risk near a social venue during a usual high-urge hour.",
                caregiver_profile_id=caregiver["id"],
                intensity=4,
                lat_coarse=13.082,
                lng_coarse=80.270,
            )
            return recovery

    recovery = create_profile(
        substance="alcohol",
        days_sober=14,
        support_person="Demo Sponsor Priya",
        mode="self",
    )
    caregiver = create_profile(
        substance="alcohol",
        days_sober=0,
        support_person="Linked to Demo User",
        mode="caregiver",
    )
    link = create_link_code(recovery["id"])
    claim_link_code(link["code"], caregiver["id"])

    # Spread ~10 urges across realistic evening hours over the past week.
    base = datetime.now(UTC)
    samples = [
        (3, "Passed a liquor store after work", 1, 19),
        (4, "Weekend party invitation", 2, 21),
        (2, "Stress after meeting", 3, 18),
        (5, "Friday night craving peak", 4, 21),
        (3, "Saw old drinking friends", 4, 20),
        (2, "Morning urge after poor sleep", 5, 8),
        (4, "Office happy hour pressure", 5, 19),
        (3, "Lonely evening at home", 6, 22),
        (1, "Mild afternoon craving", 6, 15),
        (4, "Bar near metro station", 0, 20),
    ]
    for intensity, note, days_ago, hour in samples:
        ts = (base - timedelta(days=days_ago)).replace(
            hour=hour, minute=15, second=0, microsecond=0
        )
        log_urge_at(recovery["id"], intensity, note, ts.isoformat())

    add_alert(
        recovery["id"],
        "sos",
        "SOS activated",
        "Intensity 5 grounding started. Person asked for support.",
        caregiver_profile_id=caregiver["id"],
        intensity=5,
    )
    add_alert(
        recovery["id"],
        "guardian",
        "Guardian pre-relapse warning",
        "Elevated risk near a social venue during a usual high-urge hour.",
        caregiver_profile_id=caregiver["id"],
        intensity=4,
        lat_coarse=13.082,
        lng_coarse=80.270,
    )
    add_guardian_event(
        recovery["id"],
        score=0.78,
        temporal=0.7,
        spatial=0.8,
        acoustic=0.6,
        setting="social_venue",
        lat_coarse=13.082,
        lng_coarse=80.270,
        nudged=True,
    )
    return recovery
