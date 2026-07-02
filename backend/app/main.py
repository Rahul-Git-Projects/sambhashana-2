"""Sambhashana — application factory."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.core.logging import setup_logging, get_logger
from app.db.repository import Repository
from app.services.google_service import GoogleService
from app.services.pipeline import CallPipeline

logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    setup_logging(s.debug)
    app.state.repo = Repository(s.db_path)
    app.state.google = GoogleService(s)
    app.state.pipeline = CallPipeline(s, app.state.repo)
    logger.info("%s v%s starting (whisper=%s, model=%s)",
                s.app_name, s.app_version, s.whisper_model, s.claude_model)
    if not app.state.google.configured:
        logger.warning("Google OAuth not configured — sign-in will be unavailable")
    if not s.anthropic_api_key:
        logger.warning("ANTHROPIC_API_KEY not set — summarisation will fail")
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, version=s.app_version,
                  description="Telugu Google Meet calls → English summary PDFs, locally.",
                  lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[s.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix=s.api_prefix)
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port, reload=s.debug)
