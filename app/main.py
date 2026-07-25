"""SteadyOn FastAPI application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import ROOT_DIR, get_settings
from app.db import init_db
from app.routers import caregiver, journey, learn, onboarding, scan, scripts, sos
from app.schemas import HealthResponse
from app.security import RateLimitMiddleware, SecurityHeadersMiddleware
from app.services.gemini import get_gemini
from app.services.rag import get_kb

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("steadyon")

WEB_DIR = ROOT_DIR / "web"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    get_kb().load()
    try:
        await get_kb().ensure_embeddings()
    except Exception as exc:  # pragma: no cover
        logger.warning("Startup embeddings skipped: %s", exc)
    logger.info(
        "SteadyOn ready. Gemini configured=%s",
        get_gemini().configured,
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    init_db()
    application = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(RateLimitMiddleware)

    application.include_router(onboarding.router)
    application.include_router(sos.router)
    application.include_router(scripts.router)
    application.include_router(caregiver.router)
    application.include_router(learn.router)
    application.include_router(scan.router)
    application.include_router(journey.router)

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            app=settings.app_name,
            gemini_configured=get_gemini().configured,
        )

    if WEB_DIR.exists():
        application.mount("/assets", StaticFiles(directory=str(WEB_DIR)), name="assets")

        @application.get("/")
        def index() -> FileResponse:
            return FileResponse(WEB_DIR / "index.html")

        @application.get("/manifest.json")
        def manifest() -> FileResponse:
            return FileResponse(WEB_DIR / "manifest.json")

        @application.get("/sw.js")
        def service_worker() -> FileResponse:
            return FileResponse(
                WEB_DIR / "sw.js",
                media_type="application/javascript",
                headers={"Service-Worker-Allowed": "/"},
            )

        @application.get("/app.js")
        def app_js() -> FileResponse:
            return FileResponse(WEB_DIR / "app.js", media_type="application/javascript")

        @application.get("/styles.css")
        def styles() -> FileResponse:
            return FileResponse(WEB_DIR / "styles.css", media_type="text/css")

    return application


app = create_app()
