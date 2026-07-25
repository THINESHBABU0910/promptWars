"""Crisis triage truth table."""

from app.services.safety import triage


def test_no_crisis_for_ordinary_urge():
    result = triage("I want a drink after work but I am staying sober")
    assert result.crisis is False


def test_suicide_language_is_crisis():
    result = triage("I want to kill myself tonight")
    assert result.crisis is True
    assert any(h["number"] == "112" for h in result.helplines)
    assert any(h["number"] == "14416" for h in result.helplines)


def test_overdose_language_is_crisis():
    result = triage("I think they overdose and can't breathe")
    assert result.crisis is True
    assert "Immediate safety" in result.message


def test_empty_text_not_crisis():
    assert triage(None).crisis is False
    assert triage("").crisis is False


def test_self_harm_language_is_crisis():
    result = triage("I might self-harm if this continues")
    assert result.crisis is True
