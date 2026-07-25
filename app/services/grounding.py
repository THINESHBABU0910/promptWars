"""Citation integrity and forbidden-content validation for AI outputs."""

from __future__ import annotations

import re
from typing import Any

PHONE_CANDIDATE_RE = re.compile(r"\+?\d(?:[\d\-\s().]*\d)?")
DOSAGE_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ml|µg|ug)\b", re.IGNORECASE)
# A clinical claim needs a condition word, not just "you have". Matching the
# bare phrase rejected ordinary encouragement ("you have already come this far")
# and silently forced almost every AI response back to the canned bank.
CONDITION_WORDS = (
    r"disorder|addiction|dependence|dependency|disease|illness|condition|"
    r"syndrome|diagnosis|withdrawal|psychosis|depression|anxiety disorder"
)
DIAGNOSIS_RE = re.compile(
    rf"\byou (?:have|are diagnosed with|suffer from)\b(?=[^.!?]{{0,60}}?\b(?:{CONDITION_WORDS})\b)"
    rf"|\bdiagnos(?:is|ed|ing)\b"
    rf"|\bprescription(?: for)?\b"
    rf"|\bI (?:can )?(?:diagnose|prescribe)\b",
    re.IGNORECASE,
)

DIGIT_RUN_RE = re.compile(r"\d+")

# Dialable numbers group their digits ("1800-599-0019", "+91 98765 43210") or
# form a short code ("14416"). Grounding scripts count in single digits
# ("5 4 3 2 1", "10 9 8 7 6 5 4 3 2 1"), so requiring a grouped run keeps those
# clinically important cues from being mistaken for invented helplines.
MIN_PHONE_DIGITS = 7
MIN_GROUPED_RUN = 3
MIN_SHORTCODE_RUN = 5


def looks_like_phone_number(text: str) -> bool:
    if not text:
        return False
    for match in PHONE_CANDIDATE_RE.finditer(text):
        runs = [len(run) for run in DIGIT_RUN_RE.findall(match.group())]
        if not runs:
            continue
        total = sum(runs)
        longest = max(runs)
        if longest >= MIN_SHORTCODE_RUN:
            return True
        if total >= MIN_PHONE_DIGITS and longest >= MIN_GROUPED_RUN:
            return True
    return False


def has_forbidden_content(text: str) -> bool:
    """Reject invented helplines, dosages, or diagnosis claims."""
    if not text:
        return False
    if looks_like_phone_number(text):
        return True
    if DOSAGE_RE.search(text):
        return True
    if DIAGNOSIS_RE.search(text):
        return True
    return False


def filter_citations(
    citation_ids: list[str],
    passages: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Keep only citation ids that exist in the retrieved passage set."""
    by_id = {p["id"]: p for p in passages}
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for cid in citation_ids:
        if cid in by_id and cid not in seen:
            p = by_id[cid]
            out.append({"id": p["id"], "title": p["title"], "source": p["source"]})
            seen.add(cid)
    return out


def validate_learn_answer(
    answer: str,
    citation_ids: list[str],
    passages: list[dict[str, Any]],
) -> tuple[str, list[dict[str, str]], bool]:
    """
    Return (answer, citations, grounded).
    Fabricated citations are dropped; zero surviving citations or forbidden
    content forces the no-sources response.
    """
    if has_forbidden_content(answer):
        return "I don't have that in my sources.", [], False

    if answer.lower().startswith("i don't have that in my sources"):
        return answer.strip(), [], False

    citations = filter_citations(citation_ids, passages)
    if not citations:
        return "I don't have that in my sources.", [], False
    return answer.strip(), citations, True


def validate_plain_text(text: str) -> bool:
    """True when text is safe to surface (no forbidden patterns)."""
    return bool(text) and not has_forbidden_content(text)
