"""
Sambhashana — configuration.

Runs entirely on your machine. Two credentials, both in backend/.env:

  GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET   (free OAuth client — sign-in + Meet links)
  ANTHROPIC_API_KEY                          (Claude — Telugu → English summary)

Audio never leaves the machine except the transcript text sent to the
Claude API for summarisation. Transcription itself is local (Whisper).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    app_name: str = "Sambhashana"
    app_version: str = "1.0.0"
    debug: bool = False
    api_prefix: str = "/api/v1"
    host: str = "0.0.0.0"
    port: int = 8000
    frontend_origin: str = "http://localhost:5173"

    # --- Google OAuth (sign-in with Gmail + Calendar for Meet links) ---
    google_client_id: str = ""
    google_client_secret: str = ""
    oauth_redirect_uri: str = "http://localhost:8000/api/v1/auth/callback"

    # --- Claude (summarisation) ---
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-6"
    summary_max_tokens: int = 2000

    # --- Local transcription ---
    whisper_model: str = "small"      # small|medium — medium is noticeably better for Telugu
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    source_language: str = "te"       # Telugu

    # --- Storage ---
    data_dir: Path = BACKEND_ROOT / "data"
    db_path: Path = BACKEND_ROOT / "data" / "sambhashana.db"
    recordings_dir: Path = BACKEND_ROOT / "data" / "recordings"
    pdf_dir: Path = BACKEND_ROOT / "data" / "summaries"
    max_upload_mb: int = 500

    # --- Session ---
    session_secret: str = "change-me-in-.env"
    session_hours: int = 24

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    for d in (s.data_dir, s.recordings_dir, s.pdf_dir):
        d.mkdir(parents=True, exist_ok=True)
    return s
