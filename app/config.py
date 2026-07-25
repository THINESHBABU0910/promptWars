"""Application configuration and Gemini model constants."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
APP_DATA_DIR = Path(__file__).resolve().parent / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_primary_model: str = "gemini-3.1-flash-lite"
    gemini_failover_model: str = "gemini-2.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_tts_model: str = "gemini-3.1-flash-tts-preview"

    database_path: str = str(DATA_DIR / "steadyon.db")
    rate_limit_per_minute: int = 30
    max_upload_bytes: int = 4 * 1024 * 1024
    gemini_timeout_seconds: float = 12.0
    session_cookie_name: str = "steadyon_sid"
    app_name: str = "SteadyOn"
    knowledge_path: str = str(APP_DATA_DIR / "knowledge.json")
    fallbacks_path: str = str(APP_DATA_DIR / "fallbacks.json")


@lru_cache
def get_settings() -> Settings:
    return Settings()
