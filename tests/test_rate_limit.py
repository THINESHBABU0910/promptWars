"""Rate limit tiering — the fix for demo-time 429 storms."""

from __future__ import annotations

import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.security import RateLimitMiddleware


def _app(limit: int | None = None) -> TestClient:
    async def ok(_request):
        return PlainTextResponse("ok")

    routes = [
        Route("/js/main.js", ok),
        Route("/styles.css", ok),
        Route("/api/config", ok),
        Route("/api/sos", ok, methods=["GET"]),
        Route("/api/link/status", ok),
        Route("/api/other", ok),
    ]
    app = Starlette(routes=routes)
    app.add_middleware(RateLimitMiddleware, limit_per_minute=limit)
    return TestClient(app)


@pytest.mark.parametrize("path", ["/js/main.js", "/styles.css", "/api/config"])
def test_static_and_config_are_never_rate_limited(path):
    """A page load pulls ~20 modules; these must not consume the API budget."""
    client = _app(limit=2)
    for _ in range(30):
        assert client.get(path).status_code == 200


def test_ai_tier_is_tighter_than_read_tier(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_AI_PER_MINUTE", "3")
    monkeypatch.setenv("RATE_LIMIT_READ_PER_MINUTE", "50")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "50")
    from app.config import get_settings

    get_settings.cache_clear()
    client = _app()

    codes = [client.get("/api/sos").status_code for _ in range(5)]
    assert codes.count(200) == 3
    assert codes[-1] == 429

    # The generous read tier stays open even after the AI tier is exhausted.
    assert client.get("/api/link/status").status_code == 200
    get_settings.cache_clear()


def test_429_includes_retry_after_header():
    client = _app(limit=1)
    assert client.get("/api/other").status_code == 200
    res = client.get("/api/other")
    assert res.status_code == 429
    assert res.headers["Retry-After"].isdigit()
    assert res.json()["retry_after"] >= 0
    # Message must be reassuring, not raw technical noise.
    assert "data is safe" in res.json()["detail"]


def test_remaining_header_decrements():
    client = _app(limit=10)
    first = int(client.get("/api/other").headers["X-RateLimit-Remaining"])
    second = int(client.get("/api/other").headers["X-RateLimit-Remaining"])
    assert second == first - 1


def test_buckets_are_isolated_per_ip():
    client = _app(limit=1)
    assert client.get("/api/other", headers={"x-forwarded-for": "1.1.1.1"}).status_code == 200
    assert client.get("/api/other", headers={"x-forwarded-for": "1.1.1.1"}).status_code == 429
    assert client.get("/api/other", headers={"x-forwarded-for": "2.2.2.2"}).status_code == 200
