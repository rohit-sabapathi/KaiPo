"""
SHA-256 keyed Extraction Cache for repeatable KaiPo outputs.

Key = SHA-256(all input bytes + extraction model id + PROMPT_VERSION + RULEBOOK_VERSION).
Fallback model results are NEVER cached.
"""
from __future__ import annotations

import hashlib
import json
from typing import Optional

from .config import EXTRACTION_CACHE_DIR
from .rulebook import RULEBOOK_VERSION
from .schemas import ExtractionPayload


def compute_extraction_cache_key(
    *,
    text_content: str = "",
    pdf_bytes: Optional[bytes] = None,
    prior_pdf_bytes: Optional[bytes] = None,
    audio_bytes: Optional[bytes] = None,
    model_id: str,
    prompt_version: str,
) -> str:
    h = hashlib.sha256()
    h.update(f"model={model_id}|prompt={prompt_version}|rulebook={RULEBOOK_VERSION}\n".encode("utf-8"))
    h.update(b"TEXT:")
    h.update((text_content or "").encode("utf-8"))
    h.update(b"\nPDF:")
    if pdf_bytes:
        h.update(pdf_bytes)
    h.update(b"\nPRIOR_PDF:")
    if prior_pdf_bytes:
        h.update(prior_pdf_bytes)
    h.update(b"\nAUDIO:")
    if audio_bytes:
        h.update(audio_bytes)
    return h.hexdigest()


def load_cached_extraction(cache_key: str) -> Optional[ExtractionPayload]:
    path = EXTRACTION_CACHE_DIR / f"{cache_key}.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return ExtractionPayload.model_validate(data["extraction"])
    except Exception:
        return None


def save_cached_extraction(
    cache_key: str,
    extraction: ExtractionPayload,
    *,
    model_id: str,
    prompt_version: str,
    used_fallback: bool,
) -> bool:
    """Persist extraction ONLY when the pinned primary model succeeded (never cache fallbacks)."""
    if used_fallback:
        return False
    path = EXTRACTION_CACHE_DIR / f"{cache_key}.json"
    payload = {
        "cache_key": cache_key,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "rulebook_version": RULEBOOK_VERSION,
        "extraction": extraction.model_dump(mode="json"),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return True
