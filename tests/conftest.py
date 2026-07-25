"""Shared fixtures — temp DB, mocked Gemini, FastAPI test client."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure env before app imports bind settings
os.environ["GEMINI_API_KEY"] = ""
os.environ["DATABASE_PATH"] = str(Path(__file__).parent / "_test_steadyon.db")
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"


@pytest.fixture(autouse=True)
def _clean_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "1000")

    from app.config import get_settings
    from app.db import init_db
    from app.services.gemini import reset_gemini_for_tests
    from app.services.rag import reset_kb_for_tests

    get_settings.cache_clear()
    reset_gemini_for_tests()
    reset_kb_for_tests()
    init_db()
    yield
    get_settings.cache_clear()
    reset_gemini_for_tests()
    reset_kb_for_tests()
    if db_path.exists():
        try:
            db_path.unlink()
        except OSError:
            # Windows may delay releasing the file handle; temp dir cleans up later.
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
    """Patch GeminiService methods to avoid network calls."""

    class FakeGemini:
        configured = True

        async def generate_text(self, prompt, *, cache_namespace, temperature=0.4, use_cache=True):
            if "Return JSON with keys script" in prompt:
                return (
                    '{"script":"I am not drinking tonight.","practice_prompt":"Say it twice."}',
                    "gemini",
                )
            if "Return JSON with keys digest" in prompt:
                return '{"digest":"Keep evenings structured.","risk_level":"moderate"}', "gemini"
            if "Answer ONLY using the retrieved passages" in prompt:
                return (
                    '{"answer":"Urges rise and fall like a wave.","citation_ids":["urge-surfing"]}',
                    "gemini",
                )
            if "weekly reflection" in prompt:
                return "Keep using SOS early this week.", "gemini"
            return "You are safe. Breathe with the timer and text your support person.", "gemini"

        async def generate_multimodal(self, prompt, *, image_bytes, mime_type, cache_namespace="scan"):
            return (
                '{"risk_level":"moderate","summary":"Unlabeled pills need pharmacist check.",'
                '"guidance":["Do not ingest","Ask a pharmacist","Call 112 if overdose signs"]}',
                "gemini",
            )

        async def embed_texts(self, texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

    def _get():
        return FakeGemini()

    monkeypatch.setattr("app.services.gemini.get_gemini", _get)
    monkeypatch.setattr("app.routers.sos.get_gemini", _get)
    monkeypatch.setattr("app.routers.scripts.get_gemini", _get)
    monkeypatch.setattr("app.routers.caregiver.get_gemini", _get)
    monkeypatch.setattr("app.routers.learn.get_gemini", _get)
    monkeypatch.setattr("app.routers.scan.get_gemini", _get)
    monkeypatch.setattr("app.routers.journey.get_gemini", _get)
    monkeypatch.setattr("app.services.rag.get_gemini", _get)
    return FakeGemini()
