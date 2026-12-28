from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

# Load .env from project root first, then backend directory if present
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env", override=False)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# Current GA Gemini 3 models (verified via ai.google.dev docs — retired 2.0/2.5 defaults removed)
# Extraction is pinned to one model for repeatability; fallback runs are flagged and NEVER cached.
GEMINI_EXTRACTION_MODEL = os.getenv("GEMINI_EXTRACTION_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_FLASH_MODEL = os.getenv("GEMINI_FLASH_MODEL", "gemini-3.8-flash").strip()
GEMINI_PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "gemini-3.8-flash").strip()
GEMINI_TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts").strip()

SEC_USER_AGENT = os.getenv(
    "SEC_USER_AGENT", "KaiPoHackathon/1.0 (contact@example.com)"
).strip()
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

SAMPLES_DIR = BASE_DIR / "data" / "samples"
SNAPSHOTS_DIR = BASE_DIR / "data" / "snapshots"
SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
EXTRACTION_CACHE_DIR = BASE_DIR / "data" / "extraction_cache"
EXTRACTION_CACHE_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def has_valid_api_key() -> bool:
    return bool(GEMINI_API_KEY) and GEMINI_API_KEY != "your_gemini_api_key_here"
