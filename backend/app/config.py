from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

# Load .env from project root first, then backend directory if present
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env", override=False)

_PLACEHOLDER_KEY = "your_gemini_api_key_here"


def _build_api_key_pool() -> list[str]:
    """Load unique valid Gemini API keys from GEMINI_API_KEYS (CSV) and GEMINI_API_KEY."""
    candidates: list[str] = []
    raw_multi = os.getenv("GEMINI_API_KEYS", "")
    for item in raw_multi.split(","):
        cleaned = item.strip()
        if cleaned and cleaned != _PLACEHOLDER_KEY and cleaned not in candidates:
            candidates.append(cleaned)
    raw_single = os.getenv("GEMINI_API_KEY", "").strip()
    if raw_single and raw_single != _PLACEHOLDER_KEY and raw_single not in candidates:
        candidates.insert(0, raw_single)
    return candidates


GEMINI_API_KEYS: list[str] = _build_api_key_pool()
GEMINI_API_KEY = GEMINI_API_KEYS[0] if GEMINI_API_KEYS else os.getenv("GEMINI_API_KEY", "").strip()

_KEY_POOL_LOCK = threading.Lock()
_KEY_RR_INDEX = 0
_KEY_COOLDOWN_UNTIL: dict[str, float] = {}


def get_api_key_pool() -> list[str]:
    return list(GEMINI_API_KEYS)


def key_label(api_key: str) -> str:
    """Return a non-secret label like 'key#1 (...abcd)' for safe logging."""
    if not api_key:
        return "key#?"
    idx = GEMINI_API_KEYS.index(api_key) + 1 if api_key in GEMINI_API_KEYS else 0
    return f"key#{idx} (…{api_key[-4:]})" if len(api_key) >= 4 else f"key#{idx}"


def pick_api_key(exclude: Optional[set[str]] = None) -> str:
    """Pick the next healthy Gemini API key in round-robin order."""
    if not GEMINI_API_KEYS:
        raise RuntimeError(
            "GEMINI_API_KEY / GEMINI_API_KEYS is missing or still set to placeholder in .env. "
            "Add your key(s) from https://aistudio.google.com/apikey and restart the backend."
        )
    global _KEY_RR_INDEX
    excluded = exclude or set()
    now = time.monotonic()
    with _KEY_POOL_LOCK:
        n = len(GEMINI_API_KEYS)
        # First pass: non-excluded and not in cooldown
        for offset in range(n):
            idx = (_KEY_RR_INDEX + offset) % n
            cand = GEMINI_API_KEYS[idx]
            if cand not in excluded and _KEY_COOLDOWN_UNTIL.get(cand, 0.0) <= now:
                _KEY_RR_INDEX = (idx + 1) % n
                return cand
        # Second pass: non-excluded even if cooled down (shortest remaining cooldown first)
        remaining = [k for k in GEMINI_API_KEYS if k not in excluded]
        if remaining:
            best = min(remaining, key=lambda k: _KEY_COOLDOWN_UNTIL.get(k, 0.0))
            _KEY_RR_INDEX = (GEMINI_API_KEYS.index(best) + 1) % n
            return best
        # Final fallback: least recently cooled down key across entire pool
        best = min(GEMINI_API_KEYS, key=lambda k: _KEY_COOLDOWN_UNTIL.get(k, 0.0))
        _KEY_RR_INDEX = (GEMINI_API_KEYS.index(best) + 1) % n
        return best


def get_ordered_api_keys() -> list[str]:
    """Return keys starting at the next round-robin slot, healthy keys before cooled-down keys."""
    if not GEMINI_API_KEYS:
        return []
    global _KEY_RR_INDEX
    now = time.monotonic()
    with _KEY_POOL_LOCK:
        n = len(GEMINI_API_KEYS)
        start = _KEY_RR_INDEX % n
        _KEY_RR_INDEX = (start + 1) % n
        rotated = GEMINI_API_KEYS[start:] + GEMINI_API_KEYS[:start]
        healthy = [k for k in rotated if _KEY_COOLDOWN_UNTIL.get(k, 0.0) <= now]
        cooled = sorted(
            [k for k in rotated if _KEY_COOLDOWN_UNTIL.get(k, 0.0) > now],
            key=lambda k: _KEY_COOLDOWN_UNTIL.get(k, 0.0),
        )
        return healthy + cooled


def mark_api_key_cooldown(api_key: str, seconds: float = 300.0) -> None:
    if not api_key:
        return
    with _KEY_POOL_LOCK:
        _KEY_COOLDOWN_UNTIL[api_key] = time.monotonic() + max(1.0, seconds)


def clear_api_key_cooldown(api_key: str) -> None:
    if not api_key:
        return
    with _KEY_POOL_LOCK:
        _KEY_COOLDOWN_UNTIL.pop(api_key, None)


def is_quota_or_key_error(exc: Exception) -> bool:
    """True when rotating to a different Gemini API key can recover (429/quota/auth)."""
    msg = str(exc).upper()
    return any(
        tok in msg
        for tok in (
            "429",
            "RESOURCE_EXHAUSTED",
            "QUOTA",
            "RATE LIMIT",
            "RATE_LIMIT",
            "API_KEY_INVALID",
            "API KEY NOT VALID",
            "PERMISSION_DENIED",
        )
    )

# Validated models verified via client.models.list() on the configured API key.
# Note: gemini-2.5-flash / gemini-2.5-pro / gemini-2.5-flash-lite return 404 for new keys.
# TTS models require api_version="v1beta" and SpeechMetadata parts on gemini-3.8-*-tts.
GEMINI_EXTRACTION_MODEL = os.getenv("GEMINI_EXTRACTION_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_FLASH_MODEL = os.getenv("GEMINI_FLASH_MODEL", "gemini-3.5-flash").strip()
GEMINI_PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "gemini-3.5-flash").strip()
GEMINI_SEARCH_MODEL = os.getenv("GEMINI_SEARCH_MODEL", GEMINI_FLASH_MODEL).strip()
GEMINI_TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-lite-tts").strip()
GEMINI_TTS_FALLBACK_MODEL = os.getenv("GEMINI_TTS_FALLBACK_MODEL", "gemini-3.8-flash-tts").strip()
GEMINI_TTS_API_VERSION = os.getenv("GEMINI_TTS_API_VERSION", "v1beta").strip()
GEMINI_FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv(
        "GEMINI_FALLBACK_MODELS",
        "gemini-3.5-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite",
    ).split(",")
    if m.strip()
]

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
    return bool(GEMINI_API_KEYS)
