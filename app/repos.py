"""Parameterized SQLite repository functions."""

from __future__ import annotations

import json
from datetime import UTC, datetime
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


def get_cached_response(cache_key: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT response_json FROM response_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if not row:
            return None
        return json.loads(row["response_json"])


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


def seed_demo_profile() -> dict[str, Any]:
    """Idempotent demo profile for judge walkthroughs."""
    with connect() as conn:
        existing = conn.execute(
            "SELECT * FROM profiles WHERE support_person = ?",
            ("Demo Sponsor Priya",),
        ).fetchone()
        if existing:
            return dict(existing)

    profile = create_profile(
        substance="alcohol",
        days_sober=14,
        support_person="Demo Sponsor Priya",
        mode="self",
    )
    for intensity, note in (
        (3, "Passed a liquor store after work"),
        (4, "Weekend party invitation"),
        (2, "Stress after meeting"),
    ):
        log_urge(profile["id"], intensity, note)
    return profile
