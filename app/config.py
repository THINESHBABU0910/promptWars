"""Application configuration and Gemini model constants."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
APP_DATA_DIR = Path(__file__).resolve().parent / "data"


def default_database_path() -> str:
    """Vercel filesystem is read-only except /tmp — use ephemeral SQLite there."""
    if os.getenv("VERCEL") == "1" or os.getenv("VERCEL_ENV"):
        return str(Path(tempfile.gettempdir()) / "steadyon.db")
    return str(DATA_DIR / "steadyon.db")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_api_key_2: str = ""
    gemini_primary_model: str = "gemini-3.1-flash-lite"
    gemini_failover_model: str = "gemini-2.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_tts_model: str = "gemini-3.1-flash-tts-preview"

    ollama_api_key: str = ""
    ollama_base_url: str = "https://ollama.com/v1"
    ollama_model: str = "gemma4:31b"
    # Extra free models tried in order after the primary one (comma separated).
    ollama_fallback_models: str = "gpt-oss:20b,qwen3:8b"

    sify_api_key: str = ""
    sify_base_url: str = "https://aigateway-uat.sifymdp.digital/api/v1/aimldev"
    sify_model: str = "gpt-4.1-mini"
    sify_fallback_models: str = "gpt-4o-mini"
    sify_embedding_model: str = "text-embedding-ada-002"

    google_maps_api_key: str = ""
    google_cloud_tts_enabled: bool = True

    # Map defaults (no hardcoded coordinates in code or frontend).
    default_lat: float = 13.0827
    default_lng: float = 80.2707
    default_region: str = "IN"
    default_language: str = "en"
    places_radius_m: int = 3000
    risk_radius_m: int = 800

    database_path: str = Field(default_factory=default_database_path)

    # Tiered rate limits (requests/minute/IP). Static assets are never counted.
    rate_limit_per_minute: int = 240
    rate_limit_ai_per_minute: int = 40
    rate_limit_read_per_minute: int = 600

    # Cache TTLs in seconds.
    cache_ttl_seconds: int = 24 * 3600
    places_cache_ttl_seconds: int = 15 * 60
    autocomplete_cache_ttl_seconds: int = 10 * 60

    # Guardian tuning (documented, auditable, configurable — never hardcoded).
    guardian_poll_seconds: int = 180
    guardian_temporal_weight: float = 0.40
    guardian_spatial_weight: float = 0.35
    guardian_acoustic_weight: float = 0.25
    guardian_audio_gate: float = 0.45
    guardian_nudge_threshold: float = 0.55
    guardian_caregiver_threshold: float = 0.75
    guardian_ambient_seconds: int = 5
    guardian_history_days: int = 14
    breathing_seconds: int = 60

    max_upload_bytes: int = 4 * 1024 * 1024
    max_audio_bytes: int = 20 * 1024 * 1024
    max_ambient_bytes: int = 5 * 1024 * 1024
    gemini_timeout_seconds: float = 12.0
    tts_timeout_seconds: float = 30.0
    http_timeout_seconds: float = 10.0
    circuit_breaker_seconds: float = 60.0
    session_cookie_name: str = "steadyon_sid"
    app_name: str = "SteadyOn"
    app_version: str = "3.0.0"
    knowledge_path: str = str(APP_DATA_DIR / "knowledge.json")
    fallbacks_path: str = str(APP_DATA_DIR / "fallbacks.json")

    @property
    def maps_enabled(self) -> bool:
        return bool((self.google_maps_api_key or "").strip())

    @staticmethod
    def _split_models(raw: str) -> list[str]:
        return [m.strip() for m in (raw or "").split(",") if m.strip()]

    @property
    def ollama_models(self) -> list[str]:
        return list(
            dict.fromkeys([self.ollama_model, *self._split_models(self.ollama_fallback_models)])
        )

    @property
    def sify_models(self) -> list[str]:
        return list(
            dict.fromkeys([self.sify_model, *self._split_models(self.sify_fallback_models)])
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
