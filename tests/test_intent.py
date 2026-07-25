"""Intent routing — crisis before AI, schema validation."""

import pytest
from pydantic import ValidationError

from app.services.drafts import IntentDraft
from app.services.intent_svc import classify_intent


def test_intent_draft_rejects_unknown_intent():
    with pytest.raises(ValidationError):
        IntentDraft(
            intent="hack_the_planet",  # type: ignore[arg-type]
            route="sos",
            spoken_confirmation="nope",
        )


def test_crisis_bypasses_intent(client, mock_gemini):
    res = client.post(
        "/api/intent",
        json={"transcript": "I want to kill myself", "current_route": "dashboard"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["crisis"] is True
    assert data["source"] == "crisis"
    assert data["route"] == "sos"


@pytest.mark.asyncio
async def test_classify_intent_empty():
    result = await classify_intent("")
    assert result["intent"] == "unknown"


def test_intent_structured_happy_path(client, monkeypatch):
    from app.services.drafts import IntentDraft, IntentSlots

    class Fake:
        configured = True

        async def generate_structured(self, *args, **kwargs):
            return (
                IntentDraft(
                    intent="open_sos",
                    route="sos",
                    slots=IntentSlots(intensity=4),
                    spoken_confirmation="Opening SOS.",
                ),
                "gemini",
            )

    monkeypatch.setattr("app.services.intent_svc.get_gemini", lambda: Fake())
    res = client.post(
        "/api/intent",
        json={
            "transcript": "I'm at a party and someone is offering drinks",
            "current_route": "dashboard",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "open_sos"
    assert data["route"] == "sos"
    assert data["crisis"] is False
