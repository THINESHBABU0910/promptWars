"""Deterministic crisis triage gate — runs before any Gemini call."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from app.config import get_settings

CRISIS_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"\b(kill myself|suicide|suicidal|end my life|want to die)\b",
        r"\b(overdose|od'd|od ed|took too many|can't breathe|cannot breathe)\b",
        r"\b(unresponsive|not breathing|blue lips|passed out cold)\b",
        r"\b(seizure|hallucinating badly|dt's|delirium tremens)\b",
        r"\b(self[- ]harm|cut myself|hang myself)\b",
    ]
]


@dataclass
class SafetyResult:
    crisis: bool
    matched: str | None = None
    message: str = ""
    helplines: list[dict[str, str]] = field(default_factory=list)


def _helplines() -> list[dict[str, str]]:
    path = Path(get_settings().fallbacks_path)
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return list(data.get("helplines", []))
    return [
        {"name": "Emergency", "number": "112", "note": "Medical emergency"},
        {"name": "Tele-MANAS", "number": "14416", "note": "Mental health support (India)"},
        {"name": "KIRAN", "number": "1800-599-0019", "note": "Mental health helpline (India)"},
    ]


def triage(text: str | None) -> SafetyResult:
    """Return a deterministic crisis card when acute risk language is present."""
    if not text:
        return SafetyResult(crisis=False)
    for pattern in CRISIS_PATTERNS:
        match = pattern.search(text)
        if match:
            return SafetyResult(
                crisis=True,
                matched=match.group(0),
                message=(
                    "Immediate safety comes first. If you or someone near you is in danger, "
                    "unresponsive, or not breathing normally, call emergency services now. "
                    "You do not have to face this alone — use the helplines below."
                ),
                helplines=_helplines(),
            )
    return SafetyResult(crisis=False)


def crisis_payload(extra_message: str | None = None) -> dict:
    result = SafetyResult(
        crisis=True,
        message=extra_message
        or (
            "Immediate safety comes first. Call emergency services if there is danger, "
            "then reach a mental health helpline."
        ),
        helplines=_helplines(),
    )
    return {
        "crisis": True,
        "message": result.message,
        "helplines": result.helplines,
        "source": "crisis",
    }
