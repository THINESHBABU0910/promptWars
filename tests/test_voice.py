"""Audio transcription endpoint validation."""

from io import BytesIO

from app.routers.voice import normalize_mime


def test_normalize_mime_strips_codec_suffix():
    assert normalize_mime("audio/webm;codecs=opus") == "audio/webm"
    assert normalize_mime("audio/ogg; codecs=opus") == "audio/ogg"
    assert normalize_mime(None) == ""


def test_transcribe_rejects_bad_type(client):
    res = client.post(
        "/api/voice/transcribe",
        files={"file": ("x.txt", BytesIO(b"hello"), "text/plain")},
    )
    assert res.status_code == 400


def test_transcribe_accepts_webm(client, mock_gemini):
    res = client.post(
        "/api/voice/transcribe",
        files={"file": ("voice.webm", BytesIO(b"fakeaudio"), "audio/webm;codecs=opus")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["text"]
    assert data["source"] == "gemini"


def test_transcribe_empty(client):
    res = client.post(
        "/api/voice/transcribe",
        files={"file": ("voice.webm", BytesIO(b""), "audio/webm")},
    )
    assert res.status_code == 400
