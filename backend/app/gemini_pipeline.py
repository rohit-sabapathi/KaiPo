from __future__ import annotations

import asyncio
import base64
import io
import json
import tempfile
import time
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional, Union

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from pypdf import PdfReader

from .config import (
    GEMINI_API_KEY,
    GEMINI_EXTRACTION_MODEL,
    GEMINI_FALLBACK_MODELS,
    GEMINI_FLASH_MODEL,
    GEMINI_PRO_MODEL,
    GEMINI_SEARCH_MODEL,
    GEMINI_TTS_API_VERSION,
    GEMINI_TTS_FALLBACK_MODEL,
    GEMINI_TTS_MODEL,
    clear_api_key_cooldown,
    get_ordered_api_keys,
    has_valid_api_key,
    is_quota_or_key_error,
    key_label,
    mark_api_key_cooldown,
    pick_api_key,
)
from .extraction_cache import (
    compute_extraction_cache_key,
    load_cached_extraction,
    save_cached_extraction,
)
from .hedging import analyze_hedging_scorecard
from .live_data import fetch_sec_quarterly_series
from .rulebook import RULEBOOK_DISCLAIMER, RULEBOOK_VERSION, UNSUPPORTED_SECTORS
from .schemas import (
    AnalysisResponse,
    AnalystView,
    AnalystViewDraft,
    AskResponse,
    CacheBenchmarkResponse,
    DebateArbiter,
    DebateAudioResponse,
    DebateTurn,
    ExtractionPayload,
    ForensicSynthesisPayload,
    GroundingResult,
    GroundingSource,
    PipelineStep,
    TrendsResult,
    VoiceForensics,
)
from .scoring import compute_bull_bear_bar, compute_health_score, compute_honesty_score
from .trends import build_trends_from_series, validate_analyst_view
from .verifier import (
    compute_fcf_reconciliation_check,
    compute_operating_margins,
    run_forensic_checks,
    verify_metrics,
)

PROMPT_VERSION = "2026.12.v4-antibias"

ANTI_BIAS_SYSTEM_INSTRUCTION = """
You are KaiPo, an institutional-grade forensic financial research assistant operating under a strict
Anti-Bias & Hallucination Control Layer grounded in FinRobot, TradingAgents, SEC-RAG, and FinBen patterns.

MANDATORY RULES (VIOLATIONS ARE UNACCEPTABLE):
1. ANTI-SYCOPHANCY & SPIN NEUTRALIZATION (FinRobot Pattern):
   - NEVER treat executive commentary ("Record Adjusted EBITDA", "unprecedented momentum",
     "transient timing shift") as verified fact.
   - Always extract VERBATIM executive quotes + page/section anchors SEPARATELY from raw reported numbers.

2. ZERO-MENTAL-MATH SEPARATION:
   - You are FORBIDDEN from calculating percentage deltas, growth rates, margins, ratios, or run-rates yourself.
   - Output ONLY raw printed numbers with strict `{value, unit, period_type}` semantics (`period_months`: 3/6/9/12).
   - Deterministic Python (`backend/app/verifier.py`) performs and verifies ALL arithmetic.

3. ANTI-SENSATIONALISM & DUAL-LENS RECONCILIATION:
   - Strictly distinguish GAAP / Ind-AS NON-CASH accounting charges (e.g., convertible note / SAFE
     fair-value revaluations, SBC / ESOP expenses, unrealized FX marks, impairments) from actual
     Operating Cash Flow and Free Cash Flow burn. Never label a non-cash mark-to-market loss as cash burn.
   - Every Receipt Card / flag MUST include a substantive `falsifier`:
     "What legitimate business context or metric would prove this concern wrong?"

4. ADVERSARIAL SYMMETRY (TradingAgents Pattern):
   - Bull and Bear cases MUST obey symmetric rigor and schemas.
   - Every Bull point and Bear point MUST cite either a verified `verifier.py` metric/check ID
     (`citation_type="verified_metric"`) or a real Google Search Grounding URL (`citation_type="grounding_url"`),
     or an exact filing span (`citation_type="filing_span"`). No unsupported rhetoric.

5. SPAN-LEVEL GROUNDING (SEC-RAG / FinBen Pattern):
   - Every claim, flag, and PromiseTracker status (`kept`, `missed`, `dropped`, `partial`, `unverifiable`)
     MUST include an exact `verbatim_quote` substring copied directly from the filing, plus
     `confidence` ("HIGH" / "MEDIUM" / "LOW") and an honest `limitation_note`.

6. MARKET & CURRENCY NORMALIZATION (Anti-US-Centric Bias):
   - Strictly separate `INR Cr` / `INR Lakh` (NSE/BSE Ind-AS) from `USD M` / `USD B` (US SEC GAAP).
   - Respect Indian digit grouping (`1,45,463`), bracketed negatives `(1,250.5)`, and consolidated vs. standalone.
   - NEVER conflate sequential QoQ comparisons (e.g., Q2 vs Q3) with YoY comparisons (e.g., Q3 2025 vs Q3 2026).

7. ACOUSTIC & CULTURAL NEUTRALITY IN AUDIO ANALYSIS (Intra-Speaker Baseline):
   - NEVER score regional accents, non-native phrasing, dialect, or natural speaking pace as deception or evasion.
   - Measure ONLY INTRA-SPEAKER shifts: compare unscripted Q&A hesitation, metric pivots, or non-answers
     exclusively against that SAME speaker's scripted opening remarks baseline.
   - Vocal hesitation is NOT proof of deception; always state this limitation honestly.

You do NOT provide financial, investment, legal, or trading advice.
""".strip()

PLAYBOOK_PATH = Path(__file__).resolve().parent / "playbook.md"
PLAYBOOK_TEXT = PLAYBOOK_PATH.read_text(encoding="utf-8") if PLAYBOOK_PATH.exists() else ""

# Validated fallback chain derived strictly from config (no hardcoded bogus model names)
GENERAL_MODEL_FALLBACKS = list(
    dict.fromkeys(
        m for m in ([GEMINI_FLASH_MODEL, GEMINI_EXTRACTION_MODEL] + list(GEMINI_FALLBACK_MODELS)) if m
    )
)


def _format_api_error(exc: Exception, max_len: int = 240) -> str:
    """Return actionable exception details instead of only the exception class name."""
    msg = " ".join(str(exc).split())
    if len(msg) > max_len:
        msg = msg[:max_len].rstrip() + "…"
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__

# In-memory store for session analyses, context caches, Analyst Views, and model cooldowns
ANALYSES_STORE: dict[str, AnalysisResponse] = {}
SOURCE_TEXT_STORE: dict[str, str] = {}
CACHE_STORE: dict[str, str] = {}
CACHE_KEY_STORE: dict[str, str] = {}
ANALYST_VIEW_CACHE: dict[str, AnalystView] = {}
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}
_MODEL_COOLDOWN_SEC_TIMEOUT = 120.0
_KEY_COOLDOWN_SEC_QUOTA = 300.0
_KEY_COOLDOWN_SEC_DAILY = 1800.0


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_client(
    timeout_ms: int = 25000,
    api_version: Optional[str] = None,
    api_key: Optional[str] = None,
) -> genai.Client:
    if not has_valid_api_key() and not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY / GEMINI_API_KEYS is missing or still set to placeholder in .env. "
            "Add your key(s) from https://aistudio.google.com/apikey and restart the backend."
        )
    chosen_key = api_key or pick_api_key()
    http_kwargs: dict = {"timeout": timeout_ms}
    if api_version:
        http_kwargs["api_version"] = api_version
    return genai.Client(
        api_key=chosen_key,
        http_options=types.HttpOptions(**http_kwargs),
    )


def _extract_tokens(response) -> tuple[Optional[int], Optional[int]]:
    usage = getattr(response, "usage_metadata", None)
    if not usage:
        return None, None
    return (
        getattr(usage, "prompt_token_count", None),
        getattr(usage, "candidates_token_count", None),
    )


def extract_pdf_text(file_bytes: bytes) -> str:
    import io

    reader = PdfReader(io.BytesIO(file_bytes))
    chunks: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = page.extract_text() or ""
        if txt.strip():
            chunks.append(f"[Page {idx}]\n{txt.strip()}")
    return "\n\n".join(chunks)


INLINE_BYTE_LIMIT = 10 * 1024 * 1024  # Switch to Gemini Files API above 10 MB


def _upload_large_file(
    client: genai.Client,
    data: bytes,
    mime_type: str,
    suffix: str,
    display_name: str,
):
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)

    try:
        uploaded = client.files.upload(
            file=str(tmp_path),
            config=types.UploadFileConfig(mime_type=mime_type, display_name=display_name),
        )
        for _ in range(30):
            state = str(getattr(uploaded, "state", "")).upper()
            if "ACTIVE" in state or state == "":
                break
            if "FAILED" in state:
                raise RuntimeError(f"Gemini Files API processing failed for {display_name}.")
            time.sleep(1.5)
            uploaded = client.files.get(name=uploaded.name)
        return uploaded
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def _build_content_parts(
    client: genai.Client,
    text_blob: str,
    pdf_bytes: Optional[bytes] = None,
    pdf_label: str = "Current Filing",
    prior_pdf_bytes: Optional[bytes] = None,
    audio_bytes: Optional[bytes] = None,
    audio_mime: Optional[str] = None,
    prompt_text: str = "",
) -> tuple[list, list[str], list]:
    parts: list = []
    modes: list[str] = []
    uploaded_refs: list = []

    if prompt_text:
        parts.append(prompt_text)
    if text_blob:
        parts.append(text_blob)

    if pdf_bytes:
        parts.append(f"\n--- Attached Multimodal PDF ({pdf_label}) ---")
        if len(pdf_bytes) > INLINE_BYTE_LIMIT:
            ref = _upload_large_file(client, pdf_bytes, "application/pdf", ".pdf", pdf_label)
            uploaded_refs.append(ref)
            parts.append(ref)
            modes.append("Files API (PDF)")
        else:
            parts.append(types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"))
            modes.append("Native PDF")

    if prior_pdf_bytes:
        parts.append("\n--- Attached Multimodal PDF (Prior Quarter Reference) ---")
        if len(prior_pdf_bytes) > INLINE_BYTE_LIMIT:
            ref = _upload_large_file(
                client, prior_pdf_bytes, "application/pdf", ".pdf", "Prior Quarter Filing"
            )
            uploaded_refs.append(ref)
            parts.append(ref)
            modes.append("Files API (Dual-Quarter)")
        else:
            parts.append(types.Part.from_bytes(data=prior_pdf_bytes, mime_type="application/pdf"))
            modes.append("Dual-Quarter")

    if audio_bytes and audio_mime:
        parts.append(
            "\n--- Attached Earnings Call Audio (listen for tone, confidence shifts, hesitation, and hedging) ---"
        )
        suffix = ".wav" if "wav" in audio_mime else (".m4a" if "mp4" in audio_mime else ".mp3")
        if len(audio_bytes) > INLINE_BYTE_LIMIT:
            ref = _upload_large_file(client, audio_bytes, audio_mime, suffix, "Earnings Call Audio")
            uploaded_refs.append(ref)
            parts.append(ref)
            modes.append("Files API (Audio)")
        else:
            parts.append(types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime))
            modes.append("Native Audio")

    return parts, modes, uploaded_refs


def _dedupe_models(models: list[str]) -> list[str]:
    out: list[str] = []
    for m in models:
        clean = (m or "").strip()
        if clean and clean not in out:
            out.append(clean)
    return out


def _generate_with_fallback(
    client: genai.Client,
    *,
    models: list[str],
    contents,
    config: types.GenerateContentConfig,
    timeout_ms: int = 25000,
    api_version: Optional[str] = None,
) -> tuple[object, str, bool, str]:
    """
    Generate content with BOTH:
      1. Automatic round-robin API key rotation & quota cooldown failover (429/RESOURCE_EXHAUSTED/auth).
      2. Model fallback chain (cooldowns apply per-model on 504/timeout only — never when a single key hits quota).
    """
    raw_chain = _dedupe_models(models)
    now = time.monotonic()
    healthy_models = [m for m in raw_chain if _MODEL_COOLDOWN_UNTIL.get(m, 0.0) <= now]
    chain = healthy_models + [m for m in raw_chain if m not in healthy_models]

    keys = get_ordered_api_keys()
    if not keys:
        keys = [GEMINI_API_KEY]
    last_exc: Optional[Exception] = None

    for idx, model_name in enumerate(chain):
        quota_only_for_model = False
        for k_idx, api_key in enumerate(keys):
            active_client = (
                client
                if (k_idx == 0 and len(keys) == 1)
                else _get_client(timeout_ms=timeout_ms, api_version=api_version, api_key=api_key)
            )
            for attempt in range(2 if (idx == 0 and k_idx == 0) else 1):
                try:
                    resp = active_client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                    _MODEL_COOLDOWN_UNTIL.pop(model_name, None)
                    clear_api_key_cooldown(api_key)
                    is_fallback = model_name != raw_chain[0]
                    notes: list[str] = []
                    if is_fallback:
                        notes.append(f"model fallback {model_name}")
                    if k_idx > 0:
                        notes.append(f"rotated to {key_label(api_key)}")
                    note = f"({' · '.join(notes)}) → " if notes else ""
                    return resp, model_name, is_fallback, note
                except Exception as exc:
                    last_exc = exc
                    msg = str(exc).upper()
                    daily_quota = any(
                        tok in msg for tok in ("PER DAY", "PERDAY", "FREE_TIER", "LIMIT: 20")
                    )
                    is_quota = is_quota_or_key_error(exc)
                    timed_out = any(
                        tok in msg for tok in ("504", "DEADLINE_EXCEEDED", "TIMEOUT", "TIMED OUT")
                    )
                    if is_quota:
                        mark_api_key_cooldown(
                            api_key,
                            _KEY_COOLDOWN_SEC_DAILY if daily_quota else _KEY_COOLDOWN_SEC_QUOTA,
                        )
                        quota_only_for_model = True
                        # Immediately rotate to the next API key for the SAME preferred model
                        break
                    if timed_out:
                        _MODEL_COOLDOWN_UNTIL[model_name] = time.monotonic() + _MODEL_COOLDOWN_SEC_TIMEOUT
                        # Timeout is model-level; move to next fallback model
                        quota_only_for_model = False
                        break
                    transient = any(
                        tok in msg for tok in ("503", "UNAVAILABLE", "HIGH DEMAND", "OVERLOADED")
                    )
                    if attempt == 0 and idx == 0 and k_idx == 0 and transient:
                        time.sleep(0.8)
                        continue
                    # Non-quota, non-transient error — try next model
                    quota_only_for_model = False
                    break
            if not quota_only_for_model:
                break

    raise last_exc if last_exc else RuntimeError("All candidate Gemini models and API keys failed.")


def _run_structured_extraction(
    client: genai.Client,
    text_blob: str,
    pdf_bytes: Optional[bytes],
    prior_pdf_bytes: Optional[bytes],
    audio_bytes: Optional[bytes],
    audio_mime: Optional[str],
    market_hint: Optional[str],
    ticker_hint: Optional[str],
    use_extraction_cache: bool = True,
) -> tuple[ExtractionPayload, PipelineStep, str, bool, bool]:
    cache_key = compute_extraction_cache_key(
        text_content=text_blob,
        pdf_bytes=pdf_bytes,
        prior_pdf_bytes=prior_pdf_bytes,
        audio_bytes=audio_bytes,
        model_id=GEMINI_EXTRACTION_MODEL,
        prompt_version=PROMPT_VERSION,
    )

    if use_extraction_cache:
        cached = load_cached_extraction(cache_key)
        if cached is not None:
            return (
                cached,
                PipelineStep(
                    step="1. Structured Extraction",
                    tool="Extraction Cache HIT (SHA-256)",
                    model=GEMINI_EXTRACTION_MODEL,
                    latency_ms=1,
                    status="cached",
                    detail=(
                        f"Cache hit ({cache_key[:10]}…) · {len(cached.metrics)} metrics, "
                        f"{len(cached.claims)} claims, basis={cached.statement_basis}, sector={cached.sector}."
                    ),
                ),
                GEMINI_EXTRACTION_MODEL,
                True,
                False,
            )

    audio_rule_block = (
        """12. MULTIMODAL AUDIO FORENSICS (AUDIO FILE ATTACHED):
    Populate `voice_forensics` natively by listening to the attached earnings call audio directly!
    - Set `audio_analyzed=true`.
    - Establish each speaker's scripted opening remarks baseline in `speaker_baselines`.
    - For each analyst Q&A challenge, append an `AcousticShiftItem` with `speaker_role`, `timestamp` (e.g. "01:42"),
      `metric_challenged`, `baseline_vs_qa_shift` (INTRA-SPEAKER comparison ONLY vs that same speaker's opening remarks),
      `evasion_type` (`DIRECT_ANSWER`, `METRIC_PIVOT`, `NON_ANSWER`, or `VOCAL_HESITATION`), `verbatim_excerpt`,
      and optional `contradicting_metric_id`.
    - STRICT NEUTRALITY: NEVER score regional accents, non-native phrasing, or natural speaking pace as deception."""
        if audio_bytes
        else "12. No audio file attached — leave `voice_forensics` as null."
    )

    prompt = f"""
You are a forensic equity analyst extracting STRICT, VERBATIM financial facts from a corporate
earnings filing, press release, or earnings call transcript/audio.

Hints (may be blank): market={market_hint or 'auto-detect US or IN'}, ticker={ticker_hint or 'auto-detect'}.

STRICT EXTRACTION RULES (ZERO-MENTAL-MATH + ANTI-BIAS):
1. Classify `sector`: one of `it_services`, `saas`, `retail`, `manufacturing_ev`, `consumer`, `banks_nbfc`, `general`.
2. Choose ONE `statement_basis` for the whole filing: `consolidated` (DEFAULT) or `standalone`.
   Set the EXACT SAME `basis` on every metric you extract. NEVER mix consolidated and standalone rows.
3. Use ONLY keys from the fixed `MetricKey` enum. Output ONLY raw {{value, unit, period_type}} numbers —
   DO NOT calculate growth rates, margins, deltas, ratios, or run-rates yourself.
4. Store `period_months` for each metric: 3 = single quarter, 6 = half-year YTD, 9 = 9M YTD, 12 = full year.
   NEVER conflate sequential QoQ comparisons with YoY comparisons — extract YoY comparable pairs whenever printed.
   IMPORTANT: Cash flow is often cumulative (6 or 9 months). If `operating_cash_flow` is 6M or 9M,
   also extract `net_income` for that EXACT SAME `period_months` (6 or 9) so cash conversion matches periods!
5. Extract `exceptional_items` for both periods when present (including non-cash convertible note/SAFE revaluations,
   restructuring, impairments, or asset sale gains). Set `included_in_operating_income=true` ONLY if the reported
   `operating_income` actually includes those exceptional items (otherwise `false` — e.g. below-the-line note revaluations!).
6. Anti-US-Centric Normalization: Handle Indian digit grouping (`1,45,463` = `145463`), bracketed negatives
   (`(1,250.5)` = `-1250.5`), and strictly separate `INR Cr` / `INR Lakh` from `USD M` / `USD B`.
   Store exact printed strings in `current_raw` / `prior_raw`, and COPY THE EXACT PRINTED SIGN from `source_row`:
   - If `source_row` prints `(39,367)` in parentheses or `-39,367`, output `-39367`.
   - If `source_row` prints `6,410.0` WITHOUT parentheses or minus sign, output POSITIVE `6410.0`.
   - NEVER add or remove a minus sign relative to `source_row` (our Python verifier rejects sign mismatches and takes `abs(capex)` automatically!).
7. EVERY metric MUST include `page_number` (when visible, e.g. from `[Page N]`) and the VERBATIM
   `source_row` copied directly from the filing containing both current and prior numbers.
   Our Python verifier rejects any metric whose numbers do not appear in `source_row`.
8. Quote 4–8 specific executive claims verbatim SEPARATELY from raw numbers, with `speaker`, `topic`, `tone`, and `location`.
9. Extract any prior-quarter promises or guidance targets for span-grounded audit.
10. List notable hedging/evasive buzzwords detected.
11. Provide BOTH `executive_summary_analyst` AND `executive_summary_simple` (plain English).
{audio_rule_block}
"""
    t0 = time.perf_counter()
    contents, media_modes, uploaded_refs = _build_content_parts(
        client=client,
        text_blob=text_blob,
        pdf_bytes=pdf_bytes,
        prior_pdf_bytes=prior_pdf_bytes,
        audio_bytes=audio_bytes,
        audio_mime=audio_mime,
        prompt_text=prompt,
    )
    try:
        resp, used_model, is_fallback, note_prefix = _generate_with_fallback(
            client,
            models=[GEMINI_EXTRACTION_MODEL] + GENERAL_MODEL_FALLBACKS,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=ANTI_BIAS_SYSTEM_INSTRUCTION,
                temperature=0.0,
                response_mime_type="application/json",
                response_schema=ExtractionPayload,
            ),
        )
    finally:
        for ref in uploaded_refs:
            try:
                client.files.delete(name=ref.name)
            except Exception:
                pass

    latency_ms = int((time.perf_counter() - t0) * 1000)
    tin, tout = _extract_tokens(resp)
    payload = ExtractionPayload.model_validate_json(resp.text)

    # Save ONLY when the pinned primary extraction model succeeded (NEVER cache fallbacks!)
    saved_to_cache = save_cached_extraction(
        cache_key,
        payload,
        model_id=GEMINI_EXTRACTION_MODEL,
        prompt_version=PROMPT_VERSION,
        used_fallback=is_fallback,
    )
    cache_note = " · cached" if saved_to_cache else " · not cached (fallback model)"

    used_modes = ["Structured JSON"] + media_modes
    step = PipelineStep(
        step="1. Structured Extraction",
        tool=" + ".join(used_modes),
        model=used_model,
        latency_ms=latency_ms,
        status="fallback" if is_fallback else "ok",
        detail=(
            f"{note_prefix}Extracted {len(payload.metrics)} metrics, "
            f"{len(payload.claims)} claims, basis={payload.statement_basis}, sector={payload.sector}{cache_note}."
        ),
        tokens_in=tin,
        tokens_out=tout,
    )
    return payload, step, used_model, False, is_fallback


def _run_google_search_grounding(
    client: genai.Client,
    company_name: str,
    ticker: str,
    market: str,
    period: str,
    enable_search: bool,
) -> tuple[GroundingResult, PipelineStep]:
    """External context ONLY — results are NEVER passed into scoring or synthesis prompts."""
    if not enable_search:
        return (
            GroundingResult(
                enabled=False,
                summary_analyst="External Google Search grounding was skipped for this run.",
                summary_simple="Live web checking was turned off for this run.",
                limitation_note="Enable Web Grounding to view external news context (never affects scores).",
            ),
            PipelineStep(
                step="3. Google Search Grounding",
                tool="Google Search Tool (Context Only)",
                model=GEMINI_FLASH_MODEL,
                latency_ms=0,
                status="skipped",
                detail="Disabled by request. Context only — does not affect scores.",
            ),
        )

    exchange_hint = "NSE/BSE India" if market == "IN" else "NASDAQ/NYSE US"
    prompt = f"""
Check live recent news, analyst reaction, and peer comparisons for:
Company: {company_name} (Ticker: {ticker}, Market: {exchange_hint}, Filing Period: {period}).

Return a concise, neutral context note covering:
- Recent earnings/market reaction or public controversy (if any)
- 2-3 peer or sector benchmark signals
- Clear note if this appears to be a synthetic/demo company with no public filings.

Use plain bullet points. Do NOT invent stock prices or fake links.
Format as:
ANALYST_SUMMARY: <2-4 sentences>
SIMPLE_SUMMARY: <2-3 plain-English sentences>
PEER_SIGNALS:
- <signal 1>
- <signal 2>
- <signal 3>
"""
    t0 = time.perf_counter()
    search_models = _dedupe_models([GEMINI_SEARCH_MODEL] + GENERAL_MODEL_FALLBACKS)
    try:
        resp, used_model, is_fb, note_prefix = _generate_with_fallback(
            client,
            models=search_models,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        tin, tout = _extract_tokens(resp)
        raw_text = resp.text or ""

        sources: list[GroundingSource] = []
        queries_used: list[str] = []
        candidates = getattr(resp, "candidates", None) or []
        if candidates:
            gm = getattr(candidates[0], "grounding_metadata", None)
            if gm:
                queries_used = list(getattr(gm, "web_search_queries", None) or [])
                chunks = getattr(gm, "grounding_chunks", None) or []
                seen_urls: set[str] = set()
                for chunk in chunks:
                    web = getattr(chunk, "web", None)
                    if web and getattr(web, "uri", None):
                        uri = web.uri
                        if uri not in seen_urls:
                            seen_urls.add(uri)
                            sources.append(
                                GroundingSource(
                                    title=getattr(web, "title", None) or uri,
                                    url=uri,
                                )
                            )

        analyst_summary = raw_text.strip()
        simple_summary = raw_text.strip()
        peer_signals: list[str] = []
        if "ANALYST_SUMMARY:" in raw_text:
            after_a = raw_text.split("ANALYST_SUMMARY:", 1)[1]
            if "SIMPLE_SUMMARY:" in after_a:
                analyst_summary, rest = after_a.split("SIMPLE_SUMMARY:", 1)
                analyst_summary = analyst_summary.strip()
                if "PEER_SIGNALS:" in rest:
                    simple_summary, bullets = rest.split("PEER_SIGNALS:", 1)
                    simple_summary = simple_summary.strip()
                    peer_signals = [
                        line.lstrip("-*• ").strip()
                        for line in bullets.splitlines()
                        if line.strip().startswith(("-", "*", "•"))
                    ][:4]
                else:
                    simple_summary = rest.strip()
            else:
                analyst_summary = after_a.strip()

        limitation = (
            "Context only (does not affect any score). Verify original source URLs directly."
            if sources
            else "No verifiable external filings matched this company name (common for demo benchmark filings)."
        )

        return (
            GroundingResult(
                enabled=True,
                summary_analyst=analyst_summary,
                summary_simple=simple_summary,
                peer_signals=peer_signals,
                sources=sources[:8],
                queries_used=queries_used[:5],
                limitation_note=limitation,
            ),
            PipelineStep(
                step="3. Google Search Grounding",
                tool="Google Search Tool (Context Only)",
                model=used_model,
                latency_ms=latency_ms,
                status="fallback" if is_fb else "ok",
                detail=(
                    f"{note_prefix}Context only (excluded from scoring) · "
                    f"{len(sources)} source URL(s), {len(queries_used)} query(s)."
                ),
                tokens_in=tin,
                tokens_out=tout,
            ),
        )
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        err_detail = _format_api_error(exc, max_len=280)
        quota_hint = (
            " (Google Search Grounding quota exhausted or disabled on this API key tier — enable billing in Google AI Studio to unlock live web grounding.)"
            if "429" in err_detail or "RESOURCE_EXHAUSTED" in err_detail.upper()
            else ""
        )
        return (
            GroundingResult(
                enabled=False,
                summary_analyst=f"Search grounding failed across {search_models}: {err_detail}{quota_hint}",
                summary_simple=(
                    "Live web search could not run on this API key right now"
                    f"{' (Search Grounding quota/tier limit reached)' if quota_hint else ''}; "
                    "analysis continues using filing facts only."
                ),
                limitation_note=f"External web context unavailable ({err_detail}). Scores remain strictly Python-verified.",
            ),
            PipelineStep(
                step="3. Google Search Grounding",
                tool="Google Search Tool (Context Only)",
                model=GEMINI_SEARCH_MODEL,
                latency_ms=latency_ms,
                status="fallback",
                detail=f"Failed ({err_detail}){quota_hint}",
            ),
        )


def _run_forensic_synthesis(
    client: genai.Client,
    extraction: ExtractionPayload,
    verified_metrics_json: str,
    python_checks_json: str,
    health_summary: str,
    honesty_summary: str,
) -> tuple[ForensicSynthesisPayload, PipelineStep]:
    """
    Explanation-only Gemini synthesis:
    - Does NOT receive Search Grounding text.
    - Does NOT choose kaipo_score, bull_score, bear_score, or verdict_label.
    - Guided by backend/app/playbook.md for wording, innocent explanations, and sector nuance.
    """
    prompt = f"""
You are a senior forensic equity analyst writing clear explanations and a grounded Bull vs. Bear
narrative for: {extraction.company_name} ({extraction.ticker} | {extraction.market} | {extraction.sector} | {extraction.period}).

CRITICAL RULES:
1. ALL scores and check statuses were ALREADY computed deterministically in Python. Do NOT invent,
   propose, or change any score.
2. Base ALL numbers strictly on the Python-verified metrics and checks below.
3. No external web search data is included here — cite ONLY filing facts and verified check outputs.
4. Use the KaiPo Playbook below to guide clear wording, innocent explanations, and sector differences.

=== KAIPO PLAYBOOK (WORDING GUIDE ONLY) ===
{PLAYBOOK_TEXT}

=== DETERMINISTIC SCORE SUMMARIES (READ-ONLY) ===
Health Score: {health_summary}
Honesty Score: {honesty_summary}

=== EXTRACTED EXECUTIVE CLAIMS ===
{json.dumps([c.model_dump() for c in extraction.claims], indent=2)}

=== PRIOR-QUARTER PROMISES TO AUDIT ===
{json.dumps([p.model_dump() for p in extraction.prior_promises], indent=2)}

=== HEDGING / BUZZWORDS DETECTED ===
{json.dumps(extraction.hedging_terms_detected)}

=== PYTHON-VERIFIED METRICS (SOURCE OF TRUTH) ===
{verified_metrics_json}

=== PYTHON FORENSIC CHECKS (SOURCE OF TRUTH) ===
{python_checks_json}

PRODUCE:
1. headline_analyst & headline_simple: crisp one-line summary matching the deterministic check outcomes.
2. 4–6 ForensicFlagDraft items based ONLY on checks that ran (green/amber/red) or material verified footnotes:
   - Pair exact executive `claim_quote` vs Python-verified `reality_summary`.
   - Include `verbatim_quote` (exact substring copied from the filing) and `section_anchor` (e.g. "Page 2 · Footnote 4").
   - Include `metric_id` matching a verified metric key or check_id.
   - MANDATORY `falsifier`: explicit, non-empty answer to "What legitimate business context or metric would prove this concern wrong?"
   - Include `accounting_nuance` whenever non-cash GAAP/Ind-AS items (convertible note/SAFE revaluation, SBC/ESOP, FX marks, impairments) diverge from Operating/Free Cash Flow.
   - Include `python_formula_used` verbatim whenever available.
   - Provide BOTH `analyst_explanation` AND `simple_explanation` (plain English).
   - Include realistic `confidence` ("HIGH"/"MEDIUM"/"LOW") and honest `limitation_note`.
3. DebateNarrativePayload (NO scores! Enforce Adversarial Symmetry):
   - 3 `bull_points` and 3 `bear_points` strictly derived from check results & verified metrics.
   - Every point MUST populate `citation_ref` (a verified `verifier.py` metric/check ID or filing section),
     `citation_type` ("verified_metric" or "filing_span"), and `verbatim_span`.
   - Neutral arbiter verdict (analyst + simple).
   - 2 items each for `what_proves_bull_wrong` and `what_proves_bear_wrong`.
4. `promise_audit`: For every prior promise provided, mark status ("kept", "missed", "dropped", "partial", "unverifiable")
   with `evidence`, `simple_explanation`, `citation`, exact `verbatim_quote`, `confidence` ("HIGH"/"MEDIUM"/"LOW"), and `limitation_note`.
5. `data_limitations`: 2–4 honest limitations (e.g., missing/unverified metrics, single-quarter window,
   basis={extraction.statement_basis}, unverified footnotes, audio unavailable, non-cash vs cash reconciliation caveats).
"""
    t0 = time.perf_counter()
    resp, used_model, is_fallback, detail_prefix = _generate_with_fallback(
        client,
        models=[GEMINI_PRO_MODEL] + GENERAL_MODEL_FALLBACKS,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=ANTI_BIAS_SYSTEM_INSTRUCTION,
            temperature=0.2,
            response_mime_type="application/json",
            response_schema=ForensicSynthesisPayload,
        ),
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)
    tin, tout = _extract_tokens(resp)
    synthesis = ForensicSynthesisPayload.model_validate_json(resp.text)

    step = PipelineStep(
        step="4. Forensic Explanations & Debate",
        tool="Playbook + Structured JSON (No Scoring)",
        model=used_model,
        latency_ms=latency_ms,
        status="fallback" if is_fallback else "ok",
        detail=(
            f"{detail_prefix}{len(synthesis.flags)} receipt cards, "
            f"{len(synthesis.promise_audit)} promise audits (scores locked by Python)."
        ),
        tokens_in=tin,
        tokens_out=tout,
    )
    return synthesis, step


def _run_analyst_view(
    client: genai.Client,
    *,
    analysis_key: str,
    extraction: ExtractionPayload,
    verified_metrics: list,
    python_checks: list,
    trends: TrendsResult,
    include_analyst_view: bool,
) -> tuple[AnalystView, PipelineStep]:
    """Generate optional, strictly validated Analyst View observations (NEVER affects any score)."""
    if not include_analyst_view:
        return (
            AnalystView(enabled=False, observations=[]),
            PipelineStep(
                step="6. Analyst View (Interpretation Only)",
                tool="Disabled",
                model="none",
                latency_ms=0,
                status="skipped",
                detail="Turned off by request (scores are identical).",
            ),
        )

    if analysis_key in ANALYST_VIEW_CACHE:
        cached_av = ANALYST_VIEW_CACHE[analysis_key].model_copy(update={"cached": True})
        return (
            cached_av,
            PipelineStep(
                step="6. Analyst View (Interpretation Only)",
                tool="Cached Interpretation",
                model=cached_av.model or GEMINI_FLASH_MODEL,
                latency_ms=1,
                status="cached",
                detail=f"Served cached Analyst View ({len(cached_av.observations)} valid observation(s)).",
            ),
        )

    prompt = f"""
You are an equity research analyst writing a brief "Analyst View" alongside KaiPo's deterministic
scores for {extraction.company_name} ({extraction.ticker} | {extraction.sector} | {extraction.period}).

RULES:
- Provide AT MOST 5 concise observations interpreting trends, seasonality, one-offs, or risks the rules may miss.
- Every observation MUST cite exact `metric_keys` and exact `periods` present in the inputs below.
- `reading` MUST be one of: "seasonal", "one-off", "possible problem", "unclear".
- STRICT ANTI-HALLUCINATION RULE: Do NOT mention ANY number that is not explicitly present in the
  TRENDS, VERIFIED METRICS, or CHECKS below! Any observation with a made-up number or missing key/period
  will be automatically REJECTED by Python.
- Do NOT suggest changing any score.

=== PLAYBOOK CONTEXT ===
{PLAYBOOK_TEXT[:3000]}

=== MULTI-QUARTER TRENDS ===
{trends.model_dump_json(indent=2)}

=== VERIFIED METRICS ===
{json.dumps([m.model_dump(include={'key', 'label', 'current_value', 'prior_value', 'delta_pct', 'period_label', 'unit'}) for m in verified_metrics], indent=2)}

=== PYTHON CHECKS ===
{json.dumps([c.model_dump(include={'check_id', 'severity', 'metric_summary'}) for c in python_checks], indent=2)}
"""
    t0 = time.perf_counter()
    try:
        resp, used_model, is_fb, _ = _generate_with_fallback(
            client,
            models=GENERAL_MODEL_FALLBACKS,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=ANTI_BIAS_SYSTEM_INSTRUCTION,
                temperature=0.3,
                response_mime_type="application/json",
                response_schema=AnalystViewDraft,
            ),
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        tin, tout = _extract_tokens(resp)
        draft = AnalystViewDraft.model_validate_json(resp.text)
        accepted, rejected_count, rejected_reasons = validate_analyst_view(
            draft,
            trends=trends,
            metrics=verified_metrics,
            checks=python_checks,
            current_period=extraction.period,
        )
        av = AnalystView(
            enabled=True,
            model=used_model,
            observations=accepted,
            rejected_count=rejected_count,
            rejected_reasons=rejected_reasons,
            cached=False,
        )
        if not is_fb:
            ANALYST_VIEW_CACHE[analysis_key] = av
        return (
            av,
            PipelineStep(
                step="6. Analyst View (Interpretation Only)",
                tool="Validated Observation Pass",
                model=used_model,
                latency_ms=latency_ms,
                status="fallback" if is_fb else "ok",
                detail=f"{len(accepted)} accepted, {rejected_count} rejected by anti-hallucination validator.",
                tokens_in=tin,
                tokens_out=tout,
            ),
        )
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return (
            AnalystView(enabled=False, observations=[], rejected_reasons=[f"Skipped ({type(exc).__name__})."]),
            PipelineStep(
                step="6. Analyst View (Interpretation Only)",
                tool="Validated Observation Pass",
                model=GEMINI_FLASH_MODEL,
                latency_ms=latency_ms,
                status="fallback",
                detail=f"Gracefully skipped ({type(exc).__name__}).",
            ),
        )


def _load_trends_safe(ticker: str, market: str, basis: str, currency: str) -> TrendsResult:
    """Fetch comparable single-quarter SEC XBRL trends for US stocks; never fail the main pipeline."""
    if market != "US" or not ticker or ticker in {"APEX", "NVCL", "ANTH", "PDF"}:
        return TrendsResult(
            status="not_enough_history",
            basis=basis,  # type: ignore[arg-type]
            quarter_count=0,
            source="none",
            note=(
                "Not enough history (upload past quarterly filings for Indian/demo stocks to unlock trends)."
                if market == "IN" or ticker in {"APEX", "NVCL", "PDF"}
                else "Not enough history."
            ),
        )
    try:
        try:
            asyncio.get_running_loop()
            # Inside FastAPI async route: run coroutine in a fresh worker thread
            from concurrent.futures import ThreadPoolExecutor

            with ThreadPoolExecutor(max_workers=1) as pool:
                raw_series = pool.submit(
                    lambda: asyncio.run(fetch_sec_quarterly_series(ticker, max_quarters=8))
                ).result(timeout=25)
        except RuntimeError:
            raw_series = asyncio.run(fetch_sec_quarterly_series(ticker, max_quarters=8))
        return build_trends_from_series(
            raw_series,
            basis=basis,  # type: ignore[arg-type]
            unit=f"{currency} M",
            source="sec_xbrl",
        )
    except Exception as exc:
        return TrendsResult(
            status="not_enough_history",
            basis=basis,  # type: ignore[arg-type]
            quarter_count=0,
            source="sec_xbrl_unavailable",
            note=f"Not enough history (SEC XBRL trend fetch unavailable: {type(exc).__name__}).",
        )


CONTEXT_CACHE_MIN_TOKENS = 4096
CONTEXT_CACHE_TIMEOUT_MS = 8000


def _try_create_context_cache(
    client: genai.Client,
    analysis_id: str,
    full_context: str,
) -> tuple[Optional[str], Optional[int], PipelineStep]:
    est_tokens = max(1, len(full_context) // 4)
    t0 = time.perf_counter()
    if est_tokens < CONTEXT_CACHE_MIN_TOKENS:
        return (
            None,
            est_tokens,
            PipelineStep(
                step="5. Context Cache Setup",
                tool="Gemini Context Caching",
                model=GEMINI_FLASH_MODEL,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="skipped",
                detail=(
                    f"Filing ~{est_tokens:,} tokens (< {CONTEXT_CACHE_MIN_TOKENS:,} min cache threshold); "
                    "direct context used for fast Q&A."
                ),
            ),
        )

    # Use a dedicated short-timeout client and rotate keys on quota/429 errors
    try:
        cache_keys = get_ordered_api_keys() or [GEMINI_API_KEY]
        now = time.monotonic()
        cache_candidates = [
            m for m in _dedupe_models([GEMINI_FLASH_MODEL, GEMINI_EXTRACTION_MODEL])
            if _MODEL_COOLDOWN_UNTIL.get(m, 0.0) <= now
        ] or [GEMINI_EXTRACTION_MODEL]
        cache = None
        cache_model = cache_candidates[0]
        cache_api_key = cache_keys[0]
        last_cache_exc: Optional[Exception] = None
        for cm in cache_candidates:
            cache_model = cm
            for ck in cache_keys:
                cache_api_key = ck
                try:
                    cache_client = _get_client(timeout_ms=CONTEXT_CACHE_TIMEOUT_MS, api_key=ck)
                    cache = cache_client.caches.create(
                        model=cm,
                        config=types.CreateCachedContentConfig(
                            display_name=f"kaipo-{analysis_id[:8]}",
                            system_instruction=ANTI_BIAS_SYSTEM_INSTRUCTION,
                            contents=[full_context],
                            ttl="1800s",
                        ),
                    )
                    clear_api_key_cooldown(ck)
                    break
                except Exception as ce:
                    last_cache_exc = ce
                    if is_quota_or_key_error(ce):
                        mark_api_key_cooldown(ck, _KEY_COOLDOWN_SEC_QUOTA)
                        continue
                    msg = str(ce).upper()
                    if any(tok in msg for tok in ("504", "DEADLINE_EXCEEDED", "TIMEOUT")):
                        _MODEL_COOLDOWN_UNTIL[cm] = time.monotonic() + _MODEL_COOLDOWN_SEC_TIMEOUT
                    break
            if cache is not None:
                break
        if cache is None:
            raise last_cache_exc if last_cache_exc else RuntimeError("Context cache unavailable.")
        cache_name = cache.name
        CACHE_STORE[analysis_id] = cache_name
        CACHE_KEY_STORE[analysis_id] = cache_api_key
        return (
            cache_name,
            est_tokens,
            PipelineStep(
                step="5. Context Cache Setup",
                tool="Gemini Context Caching",
                model=cache_model,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="cached",
                detail=f"Cached ~{est_tokens:,} tokens (30 min TTL) for fast low-cost follow-ups.",
            ),
        )
    except Exception as exc:
        return (
            None,
            est_tokens,
            PipelineStep(
                step="5. Context Cache Setup",
                tool="Gemini Context Caching",
                model=GEMINI_FLASH_MODEL,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="skipped",
                detail=f"Cache skipped ({type(exc).__name__}); direct context used for Q&A.",
            ),
        )


def run_full_analysis(
    *,
    text_content: str,
    pdf_bytes: Optional[bytes] = None,
    prior_pdf_bytes: Optional[bytes] = None,
    audio_bytes: Optional[bytes] = None,
    audio_mime: Optional[str] = None,
    market_hint: Optional[str] = None,
    ticker_hint: Optional[str] = None,
    enable_search: bool = True,
    include_analyst_view: bool = True,
    use_extraction_cache: bool = True,
    is_sample: bool = False,
    sample_id: Optional[str] = None,
) -> AnalysisResponse:
    client = _get_client()
    analysis_id = str(uuid.uuid4())
    trace: list[PipelineStep] = []

    combined_text = text_content.strip()
    if pdf_bytes:
        try:
            extracted_pdf = extract_pdf_text(pdf_bytes)
            if extracted_pdf:
                combined_text = (
                    (combined_text + "\n\n" if combined_text else "")
                    + "=== CURRENT FILING (PDF TEXT) ===\n"
                    + extracted_pdf
                )
        except Exception:
            pass
    if prior_pdf_bytes:
        try:
            extracted_prior = extract_pdf_text(prior_pdf_bytes)
            if extracted_prior:
                combined_text = (
                    (combined_text + "\n\n" if combined_text else "")
                    + "=== PRIOR QUARTER FILING (PDF TEXT) ===\n"
                    + extracted_prior
                )
        except Exception:
            pass

    # STEP 1: Pinned Structured Extraction (with SHA-256 caching; fallbacks never cached)
    extraction, step1, extraction_model, extraction_cache_hit, extraction_used_fallback = (
        _run_structured_extraction(
            client=client,
            text_blob=text_content,
            pdf_bytes=pdf_bytes,
            prior_pdf_bytes=prior_pdf_bytes,
            audio_bytes=audio_bytes,
            audio_mime=audio_mime,
            market_hint=market_hint,
            ticker_hint=ticker_hint,
            use_extraction_cache=use_extraction_cache,
        )
    )
    trace.append(step1)

    # STEP 2: Pure Python Grounding Verification, 11 Checks, BOTH Scores & Hedging Scorecard
    t_py = time.perf_counter()
    verified_metrics, unverified_metrics = verify_metrics(
        extraction.metrics,
        expected_basis=extraction.statement_basis,
        source_text=combined_text,
        require_source_row=bool(combined_text),
    )
    # Also compute ex-exceptional operating margins summary for display/debugging
    _ = compute_operating_margins(verified_metrics)
    python_checks = run_forensic_checks(verified_metrics, sector=extraction.sector)
    fcf_recon_check = compute_fcf_reconciliation_check(verified_metrics)
    health_detail = compute_health_score(python_checks, sector=extraction.sector)
    honesty_detail = compute_honesty_score(extraction.claims, python_checks, fcf_recon_check)
    bull_score, bear_score = compute_bull_bear_bar(health_detail.score)
    hedging_scorecard = analyze_hedging_scorecard(
        claims=extraction.claims,
        extra_detected_terms=extraction.hedging_terms_detected,
        raw_text=combined_text,
    )
    py_ms = max(1, int((time.perf_counter() - t_py) * 1000))
    trace.append(
        PipelineStep(
            step="2. Deterministic Scoring Engine",
            tool=f"Python Verifier + rulebook v{RULEBOOK_VERSION}",
            model="deterministic-python",
            latency_ms=py_ms,
            status="ok",
            detail=(
                f"Verified {len(verified_metrics)} metrics ({len(unverified_metrics)} excluded) · "
                f"Health: {health_detail.score if health_detail.score is not None else health_detail.status_label} "
                f"({health_detail.coverage_text}) · "
                f"Honesty: {honesty_detail.score if honesty_detail.score is not None else honesty_detail.status_label}."
            ),
        )
    )

    # STEP 3: Google Search Grounding (CONTEXT ONLY — never fed into scoring or synthesis)
    grounding, step3 = _run_google_search_grounding(
        client=client,
        company_name=extraction.company_name,
        ticker=extraction.ticker,
        market=extraction.market,
        period=extraction.period,
        enable_search=enable_search,
    )
    trace.append(step3)

    # STEP 4: Playbook-Guided Explanation Synthesis (NO scores chosen by Gemini, NO search text)
    verified_metrics_json = json.dumps([m.model_dump() for m in verified_metrics], indent=2)
    python_checks_json = json.dumps([c.model_dump() for c in python_checks], indent=2)
    health_summary = f"{health_detail.score if health_detail.score is not None else 'N/A'} ({health_detail.verdict_label}, {health_detail.coverage_text})"
    honesty_summary = f"{honesty_detail.score if honesty_detail.score is not None else 'N/A'} ({honesty_detail.status_label}, {honesty_detail.testable_count} testable claims)"
    synthesis, step4 = _run_forensic_synthesis(
        client=client,
        extraction=extraction,
        verified_metrics_json=verified_metrics_json,
        python_checks_json=python_checks_json,
        health_summary=health_summary,
        honesty_summary=honesty_summary,
    )
    trace.append(step4)

    # Build final DebateArbiter strictly injecting Python-computed bull/bear scores
    debate = DebateArbiter(
        bull_score=bull_score,
        bear_score=bear_score,
        **synthesis.debate.model_dump(),
    )

    # STEP 5: Context Cache Setup for Follow-Up Q&A
    qa_context = (
        f"{combined_text}\n\n"
        f"=== VERIFIED PYTHON METRICS ===\n{verified_metrics_json}\n\n"
        f"=== PYTHON FORENSIC CHECKS ===\n{python_checks_json}\n"
    )
    cache_name, est_tokens, step5 = _try_create_context_cache(client, analysis_id, qa_context)
    trace.append(step5)

    # STEP 6: Trends & Validated Analyst View (neither affects ANY score)
    trends = _load_trends_safe(
        ticker=extraction.ticker,
        market=extraction.market,
        basis=extraction.statement_basis,
        currency=extraction.currency,
    )
    av_cache_key = compute_extraction_cache_key(
        text_content=text_content + f"|av={include_analyst_view}|t={trends.quarter_count}",
        pdf_bytes=pdf_bytes,
        prior_pdf_bytes=prior_pdf_bytes,
        audio_bytes=audio_bytes,
        model_id=GEMINI_FLASH_MODEL,
        prompt_version=PROMPT_VERSION,
    )
    analyst_view, step6 = _run_analyst_view(
        client=client,
        analysis_key=av_cache_key,
        extraction=extraction,
        verified_metrics=verified_metrics,
        python_checks=python_checks,
        trends=trends,
        include_analyst_view=include_analyst_view,
    )
    trace.append(step6)

    limitations = list(synthesis.data_limitations)
    if unverified_metrics:
        limitations.insert(
            0,
            f"{len(unverified_metrics)} extracted metric(s) failed verbatim source-row or basis verification and were excluded from scoring.",
        )
    if extraction.sector in UNSUPPORTED_SECTORS:
        limitations.insert(
            0,
            "Sector not supported yet: banks and NBFCs use deposit/loan accounting that corporate checks do not cover.",
        )
    if extraction_used_fallback:
        limitations.insert(
            0,
            f"Extraction used fallback model '{extraction_model}' (result not cached for repeatability).",
        )

    # Ensure anti-bias voice forensics is attached ONLY when audio was actually supplied
    voice_forensics: Optional[VoiceForensics] = None
    if audio_bytes and extraction.voice_forensics is not None:
        voice_forensics = extraction.voice_forensics
        if not voice_forensics.audio_analyzed:
            voice_forensics.audio_analyzed = True

    result = AnalysisResponse(
        analysis_id=analysis_id,
        is_sample=is_sample,
        sample_id=sample_id,
        company_name=extraction.company_name,
        ticker=extraction.ticker,
        market=extraction.market,
        sector=extraction.sector,
        sector_supported=extraction.sector not in UNSUPPORTED_SECTORS,
        statement_basis=extraction.statement_basis,
        currency=extraction.currency,
        period=extraction.period,
        kaipo_score=health_detail.score,
        verdict_label=health_detail.verdict_label,
        headline_analyst=synthesis.headline_analyst,
        headline_simple=synthesis.headline_simple,
        executive_summary_analyst=extraction.executive_summary_analyst,
        executive_summary_simple=extraction.executive_summary_simple,
        metrics=verified_metrics,
        unverified_metrics=unverified_metrics,
        python_checks=python_checks,
        flags=synthesis.flags,
        claims=extraction.claims,
        debate=debate,
        promise_audit=synthesis.promise_audit,
        grounding=grounding,
        hedging_terms_detected=extraction.hedging_terms_detected,
        hedging_scorecard=hedging_scorecard,
        voice_forensics=voice_forensics,
        health_score=health_detail.score,
        health_detail=health_detail,
        honesty_score=honesty_detail.score,
        honesty_detail=honesty_detail,
        rulebook_version=RULEBOOK_VERSION,
        rulebook_disclaimer=RULEBOOK_DISCLAIMER,
        extraction_model=extraction_model,
        extraction_cache_hit=extraction_cache_hit,
        extraction_used_fallback=extraction_used_fallback,
        trends=trends,
        analyst_view=analyst_view,
        data_limitations=limitations,
        pipeline_trace=trace,
        cache_available=bool(cache_name),
        cache_name=cache_name,
        cache_token_estimate=est_tokens,
        generated_at=_now_iso(),
    )

    ANALYSES_STORE[analysis_id] = result
    SOURCE_TEXT_STORE[analysis_id] = qa_context
    return result


def ask_filing(
    *,
    analysis_id: str,
    question: str,
    use_cache: bool = True,
    use_code_execution: bool = True,
    use_search: bool = False,
    debate_turn_index: Optional[int] = None,
    debate_speaker: Optional[str] = None,
    debate_turn_text: Optional[str] = None,
    debate_cited_ref: Optional[str] = None,
) -> AskResponse:
    client = _get_client()
    if analysis_id not in ANALYSES_STORE:
        raise KeyError("Analysis session not found. Please run an analysis first.")

    analysis = ANALYSES_STORE[analysis_id]
    context_text = SOURCE_TEXT_STORE.get(analysis_id, "")
    cache_name = CACHE_STORE.get(analysis_id) if use_cache else None

    tools: list[types.Tool] = []
    tool_labels: list[str] = []
    if use_code_execution:
        tools.append(types.Tool(code_execution=types.ToolCodeExecution()))
        tool_labels.append("Code Execution")
    if use_search:
        tools.append(types.Tool(google_search=types.GoogleSearch()))
        tool_labels.append("Google Search Grounding")

    debate_ctx_block = ""
    if any(
        v is not None and str(v).strip() != ""
        for v in (debate_turn_index, debate_speaker, debate_turn_text, debate_cited_ref)
    ):
        turn_label = f"Turn {debate_turn_index + 1}" if debate_turn_index is not None else "Debate Turn"
        debate_ctx_block = (
            "\n=== INTERRUPTED DEBATE CONTEXT (USER PRESSED 'STOP & ASK') ===\n"
            f"- Position: {turn_label}\n"
            f"- Speaker: {debate_speaker or 'N/A'}\n"
            f"- Cited Metric / Card ID: {debate_cited_ref or 'N/A'}\n"
            f"- Spoken Excerpt: \"{debate_turn_text or 'N/A'}\"\n"
            "Address this specific debate claim directly and verify it strictly against the filing & Python math.\n"
        )

    prompt = f"""
Answer the user's question about {analysis.company_name} ({analysis.ticker}, {analysis.period}).
If the question involves any math, ratio, sensitivity, or projection, use Python Code Execution to verify it.
Format your response clearly as:
ANALYST: <concise institutional answer citing exact numbers/sections>
SIMPLE: <zero-jargon plain-English explanation in 1-3 sentences>
{debate_ctx_block}
Question: {question}
"""
    config_kwargs: dict = {
        "system_instruction": ANTI_BIAS_SYSTEM_INSTRUCTION,
        "temperature": 0.15,
    }
    if tools:
        config_kwargs["tools"] = tools

    cache_hit = False
    used_model = GEMINI_FLASH_MODEL
    is_fallback = False
    if cache_name:
        config_kwargs["cached_content"] = cache_name
        contents = prompt
        cache_hit = True
        cache_owner_key = CACHE_KEY_STORE.get(analysis_id)
        try:
            owner_client = _get_client(api_key=cache_owner_key) if cache_owner_key else client
            resp = owner_client.models.generate_content(
                model=GEMINI_FLASH_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(**config_kwargs),
            )
            t0 = time.perf_counter()
        except Exception:
            cache_hit = False
            config_kwargs.pop("cached_content", None)
            t0 = time.perf_counter()
            resp, used_model, is_fallback, _ = _generate_with_fallback(
                client,
                models=GENERAL_MODEL_FALLBACKS,
                contents=f"{context_text}\n\n{prompt}",
                config=types.GenerateContentConfig(**config_kwargs),
            )
    else:
        contents = f"{context_text}\n\n{prompt}"
        t0 = time.perf_counter()
        resp, used_model, is_fallback, _ = _generate_with_fallback(
            client,
            models=GENERAL_MODEL_FALLBACKS,
            contents=contents,
            config=types.GenerateContentConfig(**config_kwargs),
        )

    latency_ms = int((time.perf_counter() - t0) * 1000)
    tin, tout = _extract_tokens(resp)

    text_parts: list[str] = []
    python_code_parts: list[str] = []
    python_out_parts: list[str] = []
    sources: list[GroundingSource] = []

    candidates = getattr(resp, "candidates", None) or []
    if candidates:
        content = getattr(candidates[0], "content", None)
        for part in getattr(content, "parts", None) or []:
            if getattr(part, "text", None):
                text_parts.append(part.text)
            ec = getattr(part, "executable_code", None)
            if ec and getattr(ec, "code", None):
                python_code_parts.append(ec.code)
            ecr = getattr(part, "code_execution_result", None)
            if ecr and getattr(ecr, "output", None):
                python_out_parts.append(ecr.output)

        gm = getattr(candidates[0], "grounding_metadata", None)
        if gm:
            seen: set[str] = set()
            for chunk in getattr(gm, "grounding_chunks", None) or []:
                web = getattr(chunk, "web", None)
                if web and getattr(web, "uri", None) and web.uri not in seen:
                    seen.add(web.uri)
                    sources.append(
                        GroundingSource(title=getattr(web, "title", None) or web.uri, url=web.uri)
                    )

    combined = "\n".join(text_parts).strip() or (resp.text or "")
    analyst_ans = combined
    simple_ans = combined
    if "ANALYST:" in combined and "SIMPLE:" in combined:
        a_part = combined.split("ANALYST:", 1)[1]
        analyst_ans, simple_ans = a_part.split("SIMPLE:", 1)
        analyst_ans = analyst_ans.strip()
        simple_ans = simple_ans.strip()

    py_code = "\n\n".join(python_code_parts).strip() or None
    py_out = "\n".join(python_out_parts).strip() or None

    trace_step = PipelineStep(
        step="Ask the Filing",
        tool=" + ".join((["Context Cache HIT"] if cache_hit else ["Direct Context"]) + tool_labels),
        model=used_model,
        latency_ms=latency_ms,
        status="cached" if cache_hit else ("fallback" if is_fallback else "ok"),
        detail=(
            f"{'Cache hit' if cache_hit else 'Uncached'} · "
            f"Python code executed: {'yes' if py_code else 'no'} · "
            f"Web sources: {len(sources)}"
        ),
        tokens_in=tin,
        tokens_out=tout,
    )

    return AskResponse(
        answer_analyst=analyst_ans,
        answer_simple=simple_ans,
        python_code=py_code,
        python_output=py_out,
        sources=sources[:6],
        cache_hit=cache_hit,
        latency_ms=latency_ms,
        model=used_model,
        pipeline_trace=[trace_step],
    )


def fetch_grounded_earnings_brief(query: str) -> str:
    client = _get_client()
    clean = query.strip()
    if not clean:
        raise ValueError("Company name or ticker query cannot be empty.")

    prompt = f"""
Gather the LATEST publicly reported quarterly earnings filing facts for this company name or ticker: {clean}.
If a free-text company name is given, first resolve its official legal company name, primary stock ticker,
and exchange/market (US NYSE/NASDAQ or India NSE/BSE) via Google Search.

Return a structured text brief containing ONLY publicly verifiable facts found via Google Search:
- Official company name, resolved ticker, exchange/market (US or IN), currency (USD or INR), and latest reported quarter/period.
- Statement basis (consolidated) and period_months (3 = single quarter, 6/9 = YTD cumulative, 12 = full year).
- Clean table formatted as:
  LINE ITEM | CURRENT | PRIOR (YoY comparable) | UNIT | PERIOD_MONTHS
  Include Revenue, Gross Profit, Operating Income, Net Income, Operating Cash Flow, CapEx,
  Accounts Receivable, Inventory (if applicable), Deferred Revenue (if applicable), Cash & Equivalents,
  Total Debt, Stock-Based Compensation, and Diluted EPS whenever publicly reported.
- Mark unavailable items as N/A — DO NOT guess, estimate, or invent numbers!
- 3–4 verbatim or closely attributed management remarks/guidance highlights (kept separate from raw numbers).
"""
    resp, _, _, _ = _generate_with_fallback(
        client,
        models=_dedupe_models([GEMINI_SEARCH_MODEL] + GENERAL_MODEL_FALLBACKS),
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=ANTI_BIAS_SYSTEM_INSTRUCTION,
            temperature=0.1,
            tools=[types.Tool(google_search=types.GoogleSearch())],
        ),
    )
    text = (resp.text or "").strip()
    if not text:
        raise RuntimeError(f"Google Search Grounding returned no earnings brief for {clean}.")

    source_lines: list[str] = []
    candidates = getattr(resp, "candidates", None) or []
    if candidates:
        gm = getattr(candidates[0], "grounding_metadata", None)
        if gm:
            seen: set[str] = set()
            for chunk in getattr(gm, "grounding_chunks", None) or []:
                web = getattr(chunk, "web", None)
                if web and getattr(web, "uri", None) and web.uri not in seen:
                    seen.add(web.uri)
                    title = getattr(web, "title", None) or web.uri
                    source_lines.append(f"- {title}: {web.uri}")

    sources_block = "\n".join(source_lines[:8]) if source_lines else "- No source URLs returned."
    return (
        f"[WEB-GROUNDED EARNINGS BRIEF — CONTEXT SOURCE FOR EXTRACTION]\n"
        f"QUERY: {clean}\n\n"
        f"{text}\n\n"
        f"=== VERIFIED WEB SOURCES ===\n{sources_block}\n\n"
        f"Limitation note: Figures gathered via Google Search Grounding (verify against official filed 10-Q/10-K/NSE-BSE PDFs). "
        f"Search Grounding context is never injected into Python scoring formulas."
    )


def benchmark_context_cache(
    *,
    analysis_id: str,
    question: str,
) -> CacheBenchmarkResponse:
    client = _get_client()
    if analysis_id not in ANALYSES_STORE:
        raise KeyError("Analysis session not found. Please run an analysis first.")

    context_text = SOURCE_TEXT_STORE.get(analysis_id, "")
    cache_name = CACHE_STORE.get(analysis_id)
    analysis = ANALYSES_STORE[analysis_id]
    prompt = f"""
Briefly answer using ONLY verified numbers for {analysis.company_name} ({analysis.ticker}, {analysis.period}):
{question}
"""
    trace: list[PipelineStep] = []

    t0 = time.perf_counter()
    uncached_resp, uncached_model, u_fb, _ = _generate_with_fallback(
        client,
        models=GENERAL_MODEL_FALLBACKS,
        contents=f"{context_text}\n\n{prompt}",
        config=types.GenerateContentConfig(temperature=0.1),
    )
    uncached_ms = int((time.perf_counter() - t0) * 1000)
    u_in, u_out = _extract_tokens(uncached_resp)
    trace.append(
        PipelineStep(
            step="Benchmark · Uncached",
            tool="Direct Context",
            model=uncached_model,
            latency_ms=uncached_ms,
            status="fallback" if u_fb else "ok",
            detail=f"Direct prompt ({u_in or '?'} input tokens).",
            tokens_in=u_in,
            tokens_out=u_out,
        )
    )

    if not cache_name:
        return CacheBenchmarkResponse(
            analysis_id=analysis_id,
            cache_available=False,
            question=question,
            uncached_ms=uncached_ms,
            uncached_tokens_in=u_in,
            model=uncached_model,
            note=(
                f"Filing is ~{analysis.cache_token_estimate or '?'} tokens — below Gemini's minimum "
                "Context Cache threshold. Upload a larger real 10-Q/10-K PDF to benchmark cache speedup."
            ),
            pipeline_trace=trace,
        )

    t1 = time.perf_counter()
    cached_resp = client.models.generate_content(
        model=GEMINI_FLASH_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.1,
            cached_content=cache_name,
        ),
    )
    cached_ms = int((time.perf_counter() - t1) * 1000)
    c_in, c_out = _extract_tokens(cached_resp)
    trace.append(
        PipelineStep(
            step="Benchmark · Cached",
            tool="Context Cache HIT",
            model=GEMINI_FLASH_MODEL,
            latency_ms=cached_ms,
            status="cached",
            detail=f"Cached prompt ({c_in or '?'} fresh input tokens).",
            tokens_in=c_in,
            tokens_out=c_out,
        )
    )

    speedup_pct = (
        round(((uncached_ms - cached_ms) / uncached_ms) * 100.0, 1)
        if uncached_ms > 0
        else None
    )
    tokens_saved = max(0, u_in - c_in) if u_in is not None and c_in is not None else None
    note = (
        f"Cached call took {cached_ms} ms vs {uncached_ms} ms uncached "
        f"({speedup_pct:+.1f}% latency delta)."
        if speedup_pct is not None
        else "Benchmark completed."
    )

    return CacheBenchmarkResponse(
        analysis_id=analysis_id,
        cache_available=True,
        question=question,
        uncached_ms=uncached_ms,
        cached_ms=cached_ms,
        speedup_pct=speedup_pct,
        uncached_tokens_in=u_in,
        cached_tokens_in=c_in,
        tokens_saved=tokens_saved,
        model=GEMINI_FLASH_MODEL,
        note=note,
        pipeline_trace=trace,
    )


class _DebateTurnDraft(BaseModel):
    speaker: Literal["Bull", "Bear"]
    role_label: str = Field(description="Either 'Company CFO (Bull)' or 'Forensic Short-Seller (Bear)'")
    text: str = Field(description="1-2 crisp spoken sentences (under 30 words) citing a specific verified number or receipt card.")
    cited_metric_or_card_id: str = Field(description="Exact verified metric key, check_id, or receipt card title/ID cited.")


class _DebateAudioScriptPayload(BaseModel):
    title: str
    turns: list[_DebateTurnDraft] = Field(min_length=6, max_length=6)


def _pcm_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 24000, channels: int = 1) -> bytes:
    """Wrap raw 16-bit PCM audio returned by Gemini TTS into a playable WAV buffer."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _normalize_wav_bytes(wav_bytes: bytes) -> bytes:
    """Rewrite WAV to a clean standard 44-byte RIFF header + PCM frames for maximum browser compatibility."""
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            fr = wf.getframerate()
            pcm = wf.readframes(wf.getnframes())
        if not pcm:
            return wav_bytes
        buf = io.BytesIO()
        with wave.open(buf, "wb") as out:
            out.setnchannels(ch)
            out.setsampwidth(sw)
            out.setframerate(fr)
            out.writeframes(pcm)
        return buf.getvalue()
    except Exception:
        return wav_bytes


def _extract_tts_audio(response) -> Optional[tuple[bytes, str]]:
    candidates = getattr(response, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        for part in getattr(content, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            if inline and getattr(inline, "data", None):
                raw = inline.data
                mime = (getattr(inline, "mime_type", None) or "audio/L16").lower()
                if isinstance(raw, str):
                    raw = base64.b64decode(raw)
                if "wav" in mime or (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"):
                    return _normalize_wav_bytes(raw), "audio/wav"
                if "mp3" in mime or "mpeg" in mime:
                    return raw, "audio/mp3"
                return _pcm_to_wav_bytes(raw, sample_rate=24000), "audio/wav"
    return None


def _estimate_turn_timings(drafts: list[_DebateTurnDraft]) -> tuple[list[DebateTurn], float]:
    """Deterministically estimate speaking window per turn (~2.6 words/sec) for synced highlighting."""
    turns: list[DebateTurn] = []
    cursor = 0.0
    for idx, d in enumerate(drafts):
        word_count = max(8, len((d.text or "").split()))
        dur = round(max(4.0, word_count / 2.6), 2)
        turns.append(
            DebateTurn(
                turn_index=idx,
                speaker=d.speaker,
                role_label=d.role_label or ("Company CFO (Bull)" if d.speaker == "Bull" else "Forensic Short-Seller (Bear)"),
                text=d.text,
                cited_metric_or_card_id=d.cited_metric_or_card_id,
                start_sec=round(cursor, 2),
                end_sec=round(cursor + dur, 2),
            )
        )
        cursor += dur
    return turns, round(cursor, 2)


def synthesize_multispeaker_tts(
    dialogue_turns: list[tuple[str, str]],
    *,
    bull_voice: str = "Puck",
    bear_voice: str = "Kore",
) -> tuple[bytes, str, str, int]:
    """
    Shared multi-speaker Gemini TTS helper used by both debate audio endpoints.

    - Uses api_version='v1beta' (required for TTS models & SpeechConfig in google-genai 3.x).
    - Sends structured Part(text=..., speech_metadata=SpeechMetadata(speaker=...)) for Gemini 3.8 TTS,
      and falls back to plain 'Speaker: text' dialogue if a fallback model rejects speech_metadata.
    - Returns: (audio_bytes, mime_type, model_used, latency_ms).
    """
    tts_models = _dedupe_models([GEMINI_TTS_MODEL, GEMINI_TTS_FALLBACK_MODEL])
    tts_keys = get_ordered_api_keys() or [GEMINI_API_KEY]
    speech_cfg = types.SpeechConfig(
        multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
            speaker_voice_configs=[
                types.SpeakerVoiceConfig(
                    speaker="Bull",
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=bull_voice)
                    ),
                ),
                types.SpeakerVoiceConfig(
                    speaker="Bear",
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=bear_voice)
                    ),
                ),
            ]
        )
    )
    normalized_turns = [
        ("Bull" if spk == "Bull" else "Bear", txt.strip())
        for spk, txt in dialogue_turns
        if (txt or "").strip()
    ]
    if not normalized_turns:
        raise RuntimeError("No dialogue turns available for TTS synthesis.")

    has_speech_metadata = hasattr(types, "SpeechMetadata")
    structured_contents = (
        [
            types.Content(
                role="user",
                parts=[
                    types.Part(
                        text=txt,
                        speech_metadata=types.SpeechMetadata(speaker=spk),
                    )
                    for spk, txt in normalized_turns
                ],
            )
        ]
        if has_speech_metadata
        else None
    )
    plain_contents = (
        "Perform this crisp, realistic financial cross-examination between Bull and Bear:\n\n"
        + "\n".join(f"{spk}: {txt}" for spk, txt in normalized_turns)
    )

    last_exc: Optional[Exception] = None
    t1 = time.perf_counter()
    for model_name in tts_models:
        attempts = (
            [structured_contents, plain_contents]
            if structured_contents is not None
            else [plain_contents]
        )
        for api_key in tts_keys:
            tts_client = _get_client(
                timeout_ms=35000,
                api_version=GEMINI_TTS_API_VERSION,
                api_key=api_key,
            )
            quota_hit = False
            for payload in attempts:
                try:
                    tts_resp = tts_client.models.generate_content(
                        model=model_name,
                        contents=payload,
                        config=types.GenerateContentConfig(
                            response_modalities=["AUDIO"],
                            speech_config=speech_cfg,
                        ),
                    )
                    extracted = _extract_tts_audio(tts_resp)
                    if not extracted:
                        raise RuntimeError(f"Model {model_name} returned no inline audio bytes.")
                    clear_api_key_cooldown(api_key)
                    audio_bytes, mime_type = extracted
                    latency_ms = int((time.perf_counter() - t1) * 1000)
                    return audio_bytes, mime_type, model_name, latency_ms
                except Exception as exc:
                    last_exc = exc
                    if is_quota_or_key_error(exc):
                        mark_api_key_cooldown(api_key, _KEY_COOLDOWN_SEC_QUOTA)
                        quota_hit = True
                        break
                    msg = str(exc).lower()
                    # Retry plain dialogue format only if the model specifically rejects speech_metadata
                    if payload is structured_contents and "speech metadata" in msg:
                        continue
                    break
            if not quota_hit:
                break

    raise last_exc if last_exc else RuntimeError("All configured Gemini TTS models and API keys failed.")


def generate_debate_audio(analysis_data: Union[dict, AnalysisResponse]) -> DebateAudioResponse:
    """
    Two-step native Gemini multi-speaker cross-examination generator:
      Step A: Flash scripts a punchy 6-turn (~35–45 sec) cross-examination between
              Bull (Company CFO) and Bear (Forensic Short-Seller), citing verified metrics/receipt cards.
      Step B: Synthesizes multi-speaker audio via shared v1beta Gemini TTS helper (Bull -> 'Puck', Bear -> 'Kore').
              Gracefully falls back to script-only with actionable error details if TTS is unavailable.
    """
    if isinstance(analysis_data, AnalysisResponse):
        data = analysis_data.model_dump()
    else:
        data = dict(analysis_data)

    analysis_id = str(data.get("analysis_id", ""))
    company_name = data.get("company_name", "Company")
    ticker = data.get("ticker", "")
    period = data.get("period", "")
    currency = data.get("currency", "USD")
    health_score = data.get("health_score", data.get("kaipo_score"))
    debate = data.get("debate") or {}
    flags = data.get("flags") or []
    metrics = data.get("metrics") or []

    client = _get_client()
    trace: list[PipelineStep] = []

    metrics_digest = "\n".join(
        f"- [{m.get('key')}] {m.get('label')}: curr={m.get('current_value')} {m.get('unit')} "
        f"(prior={m.get('prior_value')}, delta_pct={m.get('delta_pct')}, period={m.get('period_months')}M)"
        for m in metrics[:12]
    )
    flags_digest = "\n".join(
        f"- [CARD-{i + 1}] ({str(f.get('severity', '')).upper()}) {f.get('title')}: "
        f"{f.get('reality_summary')} | Falsifier: {f.get('falsifier') or 'N/A'}"
        for i, f in enumerate(flags[:6])
    )
    bull_digest = "\n".join(
        f"- {p.get('headline')} ({p.get('supporting_metric')} | ref={p.get('citation_ref') or p.get('supporting_metric')})"
        for p in (debate.get("bull_points") or [])
    )
    bear_digest = "\n".join(
        f"- {p.get('headline')} ({p.get('supporting_metric')} | ref={p.get('citation_ref') or p.get('supporting_metric')})"
        for p in (debate.get("bear_points") or [])
    )

    prompt = f"""
Script a punchy, institutional 6-turn cross-examination (~35–45 seconds spoken total) about:
{company_name} ({ticker} | {period} | {currency} | Deterministic Health Score: {health_score if health_score is not None else 'N/A'}).

VERIFIED METRICS (USE ONLY THESE — DO NOT INVENT OR RECOMPUTE NUMBERS):
{metrics_digest}

RECEIPT CARDS:
{flags_digest}

BULL POINTS:
{bull_digest}

BEAR POINTS:
{bear_digest}

STRICT RULES:
- Output EXACTLY 6 alternating turns: Bull, Bear, Bull, Bear, Bull, Bear.
- `Bull` plays "Company CFO (Bull)" defending real strengths and legitimate accounting nuances (e.g., separating non-cash charges from cash burn).
- `Bear` plays "Forensic Short-Seller (Bear)" pressing verified divergences, commitments, or margin pressure.
- EVERY turn MUST cite a specific verified metric key/number or `[CARD-N]` ID in `cited_metric_or_card_id` and mention it naturally.
- Keep each turn concise (15–24 spoken words, ~6–7 seconds) so the full audio runs ~35–45 seconds.
- Maintain strict currency/unit precision (`{currency}`, never conflate QoQ vs YoY).
"""
    t0 = time.perf_counter()
    script_resp, script_model, s_fb, _ = _generate_with_fallback(
        client,
        models=GENERAL_MODEL_FALLBACKS,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=ANTI_BIAS_SYSTEM_INSTRUCTION,
            temperature=0.35,
            response_mime_type="application/json",
            response_schema=_DebateAudioScriptPayload,
        ),
    )
    script_ms = int((time.perf_counter() - t0) * 1000)
    script_payload = _DebateAudioScriptPayload.model_validate_json(script_resp.text)
    turns, est_duration = _estimate_turn_timings(script_payload.turns)
    tin, tout = _extract_tokens(script_resp)
    trace.append(
        PipelineStep(
            step="Debate Audio · Script",
            tool="Anti-Bias Structured Cross-Exam",
            model=script_model,
            latency_ms=script_ms,
            status="fallback" if s_fb else "ok",
            detail=f"Scripted {len(turns)} grounded turns (~{est_duration:.0f}s estimated).",
            tokens_in=tin,
            tokens_out=tout,
        )
    )

    # Step B: Multi-Speaker TTS Synthesis via shared v1beta helper (Bull -> "Puck", Bear -> "Kore")
    t1 = time.perf_counter()
    try:
        audio_bytes, mime_type, tts_model_used, tts_ms = synthesize_multispeaker_tts(
            [(t.speaker, t.text) for t in turns],
            bull_voice="Puck",
            bear_voice="Kore",
        )
        audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
        if "wav" in mime_type:
            try:
                with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                    frames = wf.getnframes()
                    rate = wf.getframerate()
                    if rate > 0 and frames > 0:
                        real_dur = round(frames / float(rate), 2)
                        if real_dur > 0 and est_duration > 0:
                            scale = real_dur / est_duration
                            for turn in turns:
                                turn.start_sec = round(turn.start_sec * scale, 2)
                                turn.end_sec = round(turn.end_sec * scale, 2)
                            est_duration = real_dur
            except Exception:
                pass

        trace.append(
            PipelineStep(
                step="Debate Audio · Synthesis",
                tool=f"Gemini Multi-Speaker TTS ({GEMINI_TTS_API_VERSION})",
                model=tts_model_used,
                latency_ms=tts_ms,
                status="ok",
                detail=f"Synthesized {len(audio_bytes) // 1024} KB audio ({mime_type}, Bull: Puck, Bear: Kore).",
            )
        )
        return DebateAudioResponse(
            analysis_id=analysis_id,
            title=script_payload.title,
            turns=turns,
            audio_base64=audio_b64,
            mime_type=mime_type,
            duration_estimate_sec=est_duration,
            tts_status="gemini_tts",
            tts_model=tts_model_used,
            note=f"Synthesized via {tts_model_used} ({GEMINI_TTS_API_VERSION}, Bull: Puck, Bear: Kore).",
            pipeline_trace=trace,
        )
    except Exception as exc:
        tts_ms = int((time.perf_counter() - t1) * 1000)
        err_detail = _format_api_error(exc, max_len=280)
        trace.append(
            PipelineStep(
                step="Debate Audio · Synthesis",
                tool=f"Gemini Multi-Speaker TTS ({GEMINI_TTS_API_VERSION})",
                model=GEMINI_TTS_MODEL,
                latency_ms=tts_ms,
                status="fallback",
                detail=f"TTS failed ({err_detail}); returning synchronized script cards.",
            )
        )
        return DebateAudioResponse(
            analysis_id=analysis_id,
            title=script_payload.title,
            turns=turns,
            audio_base64="",
            mime_type="audio/wav",
            duration_estimate_sec=est_duration,
            tts_status="script_only",
            tts_model=GEMINI_TTS_MODEL,
            note=f"Gemini TTS unavailable ({err_detail}). Showing synchronized cross-examination script cards.",
            pipeline_trace=trace,
        )
