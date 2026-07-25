"""Cloud Text-to-Speech primary, Gemini TTS secondary, browser last."""

from __future__ import annotations

import logging
import struct

from app.config import get_settings
from app.security import redact_pii
from app.services.gemini import get_gemini

logger = logging.getLogger("steadyon.tts")


def pcm_to_wav(pcm: bytes, sample_rate: int = 24000, channels: int = 1) -> bytes:
    byte_rate = sample_rate * channels * 2
    data_size = len(pcm)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        byte_rate,
        channels * 2,
        16,
        b"data",
        data_size,
    )
    return header + pcm


async def synthesize(text: str) -> tuple[bytes | None, str]:
    """Return (wav_bytes, source) or (None, 'unavailable')."""
    safe = redact_pii((text or "").strip())
    if not safe:
        return None, "unavailable"

    settings = get_settings()
    if settings.google_cloud_tts_enabled:
        wav = await _cloud_tts(safe)
        if wav:
            return wav, "cloud_tts"

    wav = await get_gemini().synthesize_speech(safe)
    if wav:
        return wav, "gemini"
    return None, "unavailable"


async def _cloud_tts(text: str) -> bytes | None:
    """Uses Application Default Credentials when available; otherwise skips."""
    try:
        import asyncio

        return await asyncio.wait_for(
            asyncio.to_thread(_sync_cloud_tts, text),
            timeout=get_settings().tts_timeout_seconds,
        )
    except Exception as exc:
        logger.info("Cloud TTS unavailable: %s: %s", type(exc).__name__, exc)
        return None


def _sync_cloud_tts(text: str) -> bytes | None:
    from google.cloud import texttospeech

    client = texttospeech.TextToSpeechClient()
    synthesis_input = texttospeech.SynthesisInput(text=text[:800])
    voice = texttospeech.VoiceSelectionParams(
        language_code="en-IN",
        name="en-IN-Neural2-A",
    )
    audio_config = texttospeech.AudioConfig(
        audio_encoding=texttospeech.AudioEncoding.LINEAR16,
        sample_rate_hertz=24000,
    )
    response = client.synthesize_speech(
        input=synthesis_input,
        voice=voice,
        audio_config=audio_config,
    )
    if not response.audio_content:
        return None
    return pcm_to_wav(response.audio_content, sample_rate=24000)
