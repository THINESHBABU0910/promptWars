"""Shared fixtures — temp DB, mocked Gemini, FastAPI test client."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["GEMINI_API_KEY"] = ""
os.environ["GEMINI_API_KEY_2"] = ""
os.environ["OLLAMA_API_KEY"] = ""
os.environ["SIFY_API_KEY"] = ""
os.environ["GOOGLE_MAPS_API_KEY"] = ""
os.environ["GOOGLE_CLOUD_TTS_ENABLED"] = "false"
os.environ["DATABASE_PATH"] = str(Path(__file__).parent / "_test_steadyon.db")
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["RATE_LIMIT_AI_PER_MINUTE"] = "1000"
os.environ["RATE_LIMIT_READ_PER_MINUTE"] = "1000"


@pytest.fixture(autouse=True)
def _clean_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY_2", "")
    monkeypatch.setenv("OLLAMA_API_KEY", "")
    monkeypatch.setenv("SIFY_API_KEY", "")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    monkeypatch.setenv("GOOGLE_CLOUD_TTS_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("RATE_LIMIT_AI_PER_MINUTE", "1000")
    monkeypatch.setenv("RATE_LIMIT_READ_PER_MINUTE", "1000")

    from app.config import get_settings
    from app.db import init_db
    from app.services.cache import reset_caches_for_tests
    from app.services.gemini import reset_gemini_for_tests
    from app.services.providers.chain import reset_chain_for_tests
    from app.services.rag import reset_kb_for_tests

    get_settings.cache_clear()
    reset_caches_for_tests()
    reset_gemini_for_tests()
    reset_chain_for_tests()
    reset_kb_for_tests()
    init_db()
    yield
    get_settings.cache_clear()
    reset_caches_for_tests()
    reset_gemini_for_tests()
    reset_chain_for_tests()
    reset_kb_for_tests()
    if db_path.exists():
        try:
            db_path.unlink()
        except OSError:
            pass


@pytest.fixture
def client(_clean_db):
    from app.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def profile(client):
    res = client.post(
        "/api/profile",
        json={
            "substance": "alcohol",
            "days_sober": 14,
            "support_person": "Sponsor Priya",
            "mode": "self",
        },
    )
    assert res.status_code == 200
    return res.json()


@pytest.fixture
def mock_gemini(monkeypatch):
    from app.services.drafts import (
        AmbientDraft,
        CaregiverDraft,
        IntentDraft,
        IntentSlots,
        JourneyDraft,
        LearnDraft,
        NudgeDraft,
        ScanDraft,
        ScriptDraft,
        SosDraft,
        TranscribeDraft,
    )

    class FakeGemini:
        configured = True

        async def generate_text(self, prompt, *, cache_namespace, temperature=0.4, use_cache=True):
            return "Keep using SOS early this week.", "gemini"

        async def generate_structured(
            self,
            prompt,
            schema,
            *,
            cache_namespace,
            temperature=0.3,
            use_cache=True,
        ):
            if schema is SosDraft:
                return SosDraft(
                    intervention="You are safe. Breathe with the timer and text your support person."
                ), "gemini"
            if schema is ScriptDraft:
                return ScriptDraft(
                    script="I am not drinking tonight.", practice_prompt="Say it twice."
                ), "gemini"
            if schema is CaregiverDraft:
                return CaregiverDraft(
                    digest="Keep evenings structured.", risk_level="moderate"
                ), "gemini"
            if schema is LearnDraft:
                return LearnDraft(
                    answer="Urges rise and fall like a wave.",
                    citation_ids=["urge-surfing"],
                ), "gemini"
            if schema is JourneyDraft:
                return JourneyDraft(reflection="Keep using SOS early this week."), "gemini"
            if schema is TranscribeDraft:
                return TranscribeDraft(text="help me with a craving"), "gemini"
            if schema is IntentDraft:
                return (
                    IntentDraft(
                        intent="open_sos",
                        route="sos",
                        slots=IntentSlots(),
                        spoken_confirmation="Opening SOS.",
                    ),
                    "gemini",
                )
            if schema is NudgeDraft:
                return (
                    NudgeDraft(
                        nudge="This looks like a higher-risk moment. Want your exit script?",
                        offer="exit_script",
                    ),
                    "gemini",
                )
            if schema is AmbientDraft:
                return AmbientDraft(setting="quiet", confidence="medium"), "gemini"
            return None, "fallback"

        async def generate_multimodal_structured(
            self,
            prompt,
            schema,
            *,
            image_bytes,
            mime_type,
            temperature=0.2,
        ):
            if schema is ScanDraft:
                return (
                    ScanDraft(
                        risk_level="moderate",
                        summary="Unlabeled pills need pharmacist check.",
                        guidance=[
                            "Do not ingest",
                            "Ask a pharmacist",
                            "Call 112 if overdose signs",
                        ],
                    ),
                    "gemini",
                )
            return None, "fallback"

        async def transcribe_audio(self, audio_bytes, mime_type):
            return "help me with a craving", "gemini"

        async def synthesize_speech(self, text):
            return b"RIFF....WAVE"

        async def embed_texts(self, texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

    class FakeChain:
        configured = True
        provider_names = ["gemini-1"]

        async def generate_structured(self, *args, **kwargs):
            return await fake.generate_structured(*args, **kwargs)

        async def generate_multimodal_structured(self, *args, **kwargs):
            return await fake.generate_multimodal_structured(*args, **kwargs)

        async def generate_audio_structured(self, prompt, schema, *, audio_bytes, mime_type):
            if schema is AmbientDraft:
                return AmbientDraft(setting="social_venue", confidence="high"), "gemini"
            if schema is TranscribeDraft:
                return TranscribeDraft(text="help me with a craving"), "gemini"
            return None, "fallback"

        async def embed_texts(self, texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

        async def synthesize_speech(self, text):
            return b"RIFF....WAVE"

    fake = FakeGemini()
    fake_chain = FakeChain()

    def _get():
        return fake

    def _get_chain():
        return fake_chain

    targets = [
        "app.services.gemini.get_gemini",
        "app.services.interventions.get_gemini",
        "app.services.scripts_svc.get_gemini",
        "app.services.caregiver_svc.get_gemini",
        "app.services.learn_svc.get_gemini",
        "app.services.scan_svc.get_gemini",
        "app.services.journey_svc.get_gemini",
        "app.services.rag.get_gemini",
        "app.services.intent_svc.get_gemini",
        "app.services.guardian.get_gemini",
        "app.services.tts_svc.get_gemini",
        "app.routers.voice.get_gemini",
        "app.main.get_gemini",
    ]
    for path in targets:
        monkeypatch.setattr(path, _get)
    monkeypatch.setattr("app.services.providers.chain.get_chain", _get_chain)
    monkeypatch.setattr("app.services.guardian.get_chain", _get_chain)
    monkeypatch.setattr("app.main.get_chain", _get_chain)
    return fake
