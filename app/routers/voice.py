"""Native Gemini audio transcription and optional SOS TTS."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.config import get_settings
from app.schemas import TranscribeResponse
from app.services.gemini import get_gemini
from app.services.tts_svc import synthesize

router = APIRouter(prefix="/api/voice", tags=["voice"])

ALLOWED_AUDIO = {
    "audio/wav",
    "audio/wave",
    "audio/x-wav",
    "audio/ogg",
    "audio/webm",
    "audio/mp3",
    "audio/mpeg",
    "audio/mp4",
    "audio/m4a",
    "audio/flac",
    "audio/aac",
}


def normalize_mime(raw: str | None) -> str:
    """Strip codec suffixes like ';codecs=opus'."""
    if not raw:
        return ""
    return raw.split(";", 1)[0].strip().lower()


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe(file: UploadFile = File(...)) -> TranscribeResponse:
    mime = normalize_mime(file.content_type)
    if mime not in ALLOWED_AUDIO:
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio type. Use wav, ogg, webm, mp3, or m4a.",
        )
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty audio upload")
    max_bytes = get_settings().max_audio_bytes
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Audio too large (max {max_bytes // (1024 * 1024)}MB)",
        )

    text, source = await get_gemini().transcribe_audio(data, mime)
    return TranscribeResponse(text=text, source=source)  # type: ignore[arg-type]


@router.post("/tts")
async def tts(text: str = Form(..., max_length=800)) -> Response:
    """Cloud TTS → Gemini TTS. Returns WAV audio or 503 if unavailable."""
    wav, _source = await synthesize(text.strip())
    if not wav:
        raise HTTPException(status_code=503, detail="TTS generation failed")
    return Response(content=wav, media_type="audio/wav")
