"""Grounding and forbidden-content validation."""

from app.services.grounding import (
    filter_citations,
    has_forbidden_content,
    validate_learn_answer,
    validate_plain_text,
)


def test_rejects_phone_numbers():
    assert has_forbidden_content("Please call 1800-599-0019 now")
    assert has_forbidden_content("Reach me on +91 98765 43210")
    assert has_forbidden_content("Dial (044) 2464 0050")
    assert has_forbidden_content("Text the 14416 helpline")


def test_counting_grounding_cues_are_not_phone_numbers():
    """5-4-3-2-1 and 4-7-8 are core grounding scripts, not invented helplines."""
    assert not has_forbidden_content("Name 5 4 3 2 1 things you can sense right now.")
    assert not has_forbidden_content("Try 4-7-8 breathing: in 4, hold 7, out 8.")
    assert not has_forbidden_content("Count down 10 9 8 7 6 5 4 3 2 1 slowly.")
    assert validate_plain_text("Ground yourself: 5 4 3 2 1, then breathe out.")


def test_rejects_dosage():
    assert has_forbidden_content("Take 50 mg of naloxone")


def test_rejects_diagnosis_phrasing():
    assert has_forbidden_content("You are diagnosed with opioid use disorder")
    assert has_forbidden_content("You have alcohol use disorder")
    assert has_forbidden_content("I can write a prescription for that")
    assert has_forbidden_content("This is a diagnosis of dependence")


def test_allows_ordinary_encouragement_containing_you_have():
    """'you have' alone is support, not a clinical claim."""
    assert not has_forbidden_content("You have already protected your recovery today.")
    assert not has_forbidden_content("You have come this far and that matters.")
    assert not has_forbidden_content("It does not mean you have failed.")
    assert validate_plain_text("You have three days of strength behind you.")


def test_allows_safe_grounding_text():
    assert validate_plain_text("Breathe slowly and call your support person.")


def test_filter_citations_drops_unknown_ids():
    passages = [
        {"id": "urge-surfing", "title": "Urge", "source": "edu", "text": "..."},
        {"id": "box-breathing", "title": "Breath", "source": "edu", "text": "..."},
    ]
    cites = filter_citations(["urge-surfing", "hallucinated-id", "box-breathing"], passages)
    assert [c["id"] for c in cites] == ["urge-surfing", "box-breathing"]


def test_validate_learn_zero_citations_forces_no_sources():
    passages = [{"id": "urge-surfing", "title": "Urge", "source": "edu", "text": "wave"}]
    answer, cites, grounded = validate_learn_answer(
        "Something made up",
        ["not-real"],
        passages,
    )
    assert grounded is False
    assert cites == []
    assert "don't have that" in answer.lower()


def test_validate_learn_keeps_valid_citations():
    passages = [{"id": "urge-surfing", "title": "Urge", "source": "edu", "text": "wave"}]
    answer, cites, grounded = validate_learn_answer(
        "Urges rise and fall like a wave.",
        ["urge-surfing"],
        passages,
    )
    assert grounded is True
    assert cites[0]["id"] == "urge-surfing"
    assert "wave" in answer.lower()
