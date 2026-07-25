"""SteadyOn FastAPI application factory."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import ROOT_DIR, get_settings
from app.db import init_db
from app.routers import (
    caregiver,
    guardian,
    intent,
    journey,
    learn,
    link,
    onboarding,
    places,
    plans,
    scan,
    scripts,
    sos,
    voice,
)
from app.routers import config as config_router
from app.schemas import HealthResponse
from app.security import RateLimitMiddleware, SecurityHeadersMiddleware
from app.services.cache import purge_expired
from app.services.gemini import get_gemini
from app.services.providers.chain import get_chain
from app.services.rag import get_kb

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("steadyon")

PUBLIC_DIR = ROOT_DIR / "public"
ASSETS_DIR = PUBLIC_DIR / "assets"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    get_kb().load()
    try:
        purged = purge_expired()
        if purged:
            logger.info("Purged %d expired cache rows", purged)
    except Exception as exc:  # pragma: no cover
        logger.warning("Cache purge skipped: %s", exc)
    on_vercel = os.getenv("VERCEL") == "1" or bool(os.getenv("VERCEL_ENV"))
    if not on_vercel:
        try:
            await get_kb().ensure_embeddings()
        except Exception as exc:  # pragma: no cover
            logger.warning("Startup embeddings skipped: %s", exc)
    logger.info(
        "SteadyOn ready. Gemini configured=%s vercel=%s",
        get_gemini().configured,
        on_vercel,
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    init_db()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(RateLimitMiddleware)

    application.include_router(config_router.router)
    application.include_router(onboarding.router)
    application.include_router(sos.router)
    application.include_router(scripts.router)
    application.include_router(caregiver.router)
    application.include_router(learn.router)
    application.include_router(scan.router)
    application.include_router(journey.router)
    application.include_router(voice.router)
    application.include_router(plans.router)
    application.include_router(intent.router)
    application.include_router(link.router)
    application.include_router(places.router)
    application.include_router(guardian.router)

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        chain = get_chain()
        return HealthResponse(
            status="ok",
            app=settings.app_name,
            gemini_configured=get_gemini().configured,
            providers=chain.provider_names,
        )

    if ASSETS_DIR.exists():
        application.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

    if PUBLIC_DIR.exists():

        @application.get("/")
        def index() -> FileResponse:
            return FileResponse(PUBLIC_DIR / "index.html")

        @application.get("/manifest.json")
        def manifest() -> FileResponse:
            return FileResponse(PUBLIC_DIR / "manifest.json")

        @application.get("/sw.js")
        def service_worker() -> FileResponse:
            return FileResponse(
                PUBLIC_DIR / "sw.js",
                media_type="application/javascript",
                headers={"Service-Worker-Allowed": "/"},
            )

        @application.get("/styles.css")
        def styles() -> FileResponse:
            return FileResponse(PUBLIC_DIR / "styles.css", media_type="text/css")

        js_dir = PUBLIC_DIR / "js"
        if js_dir.exists():
            application.mount("/js", StaticFiles(directory=str(js_dir)), name="js")

        css_dir = PUBLIC_DIR / "css"
        if css_dir.exists():
            application.mount("/css", StaticFiles(directory=str(css_dir)), name="css")

    return application


app = create_app()
