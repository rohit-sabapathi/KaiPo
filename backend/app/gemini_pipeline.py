from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from google import genai
from google.genai import types
from pypdf import PdfReader

from .config import (
    GEMINI_API_KEY,
    GEMINI_FLASH_MODEL,
    GEMINI_PRO_MODEL,
    has_valid_api_key,
)
import tempfile
from pathlib import Path

from .schemas import (
    AnalysisResponse,
    AskResponse,
    CacheBenchmarkResponse,
    ExtractionPayload,
    ForensicSynthesisPayload,
    GroundingResult,
    GroundingSource,
    PipelineStep,
)
from .hedging import analyze_hedging_scorecard
from .verifier import run_forensic_checks, verify_metrics

# In-memory store for session analyses & context caches (fast for hackathon demos)
ANALYSES_STORE: dict[str, AnalysisResponse] = {}
SOURCE_TEXT_STORE: dict[str, str] = {}
CACHE_STORE: dict[str, str] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_client() -> genai.Client:
    if not has_valid_api_key():
        raise RuntimeError(
            "GEMINI_API_KEY is missing or still set to placeholder in .env. "
            "Add your key from https://aistudio.google.com/apikey and restart the backend."
        )
    return genai.Client(api_key=GEMINI_API_KEY)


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
    """Upload large PDF/audio via Gemini Files API and poll until ACTIVE."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)

    try:
        uploaded = client.files.upload(
            file=str(tmp_path),
            config=types.UploadFileConfig(mime_type=mime_type, display_name=display_name),
        )
        # Poll until processing finishes (especially important for long audio/PDF)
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
    """Build multimodal content parts, automatically upgrading >10MB files to Gemini Files API."""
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
) -> tuple[object, str, bool, str]:
    """
    Call Gemini with automatic retry on transient 503/429 high-demand spikes
    and seamless fallback across the candidate model chain.
    Returns: (response, used_model, used_fallback, note_prefix)
    """
    chain = _dedupe_models(models)
    last_exc: Optional[Exception] = None

    for idx, model_name in enumerate(chain):
        for attempt in range(2 if idx == 0 else 1):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
                is_fallback = idx > 0
                note = f"Fallback to {model_name} after {chain[0]} error ({type(last_exc).__name__}) → " if is_fallback else ""
                return resp, model_name, is_fallback, note
            except Exception as exc:
                last_exc = exc
                msg = str(exc).upper()
                transient = any(tok in msg for tok in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "HIGH DEMAND", "OVERLOADED"))
                if attempt == 0 and idx == 0 and transient:
                    time.sleep(1.5)
                    continue
                break

    raise last_exc if last_exc else RuntimeError("All candidate Gemini models failed.")


def _run_structured_extraction(
    client: genai.Client,
    text_blob: str,
    pdf_bytes: Optional[bytes],
    prior_pdf_bytes: Optional[bytes],
    audio_bytes: Optional[bytes],
    audio_mime: Optional[str],
    market_hint: Optional[str],
    ticker_hint: Optional[str],
) -> tuple[ExtractionPayload, PipelineStep]:
    prompt = f"""
You are a forensic equity analyst extracting structured facts from a corporate earnings filing,
press release, or earnings call transcript/audio.

Hints (may be blank): market={market_hint or 'auto-detect US or IN'}, ticker={ticker_hint or 'auto-detect'}.

STRICT EXTRACTION RULES:
1. Extract numeric financial figures EXACTLY as reported (do NOT calculate growth rates yourself).
2. Normalize metric keys where possible: revenue, gross_profit, operating_income, net_income,
   operating_cash_flow, capex, free_cash_flow, inventory, accounts_receivable,
   cash_and_equivalents, total_debt, eps, gross_margin_pct, guidance_revenue, deferred_revenue, sbc.
3. Capture exact current_value and prior_value in the SAME normalized unit (do NOT mix USD B with USD M, or INR Cr with INR Lakh — convert consistently if needed, e.g. 2.58B = 2580 USD M).
   Always label period_label clearly with YoY vs QoQ (e.g. 'Q2 FY26 vs Q2 FY25 (YoY)').
4. Quote 4-8 specific executive claims verbatim with speaker, topic, tone, and section/page location.
5. Detect any prior-quarter promises or guidance targets mentioned so we can audit whether they were kept.
6. List notable hedging/evasive buzzwords (e.g., "dynamic environment", "timing shift", "transient headwinds").
7. Provide BOTH executive_summary_analyst (institutional language) AND executive_summary_simple
   (zero-jargon plain English a high-school student can understand).
8. If earnings call audio is attached, set has_audio_tone_signals=true and include tone observations.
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
            models=[GEMINI_FLASH_MODEL, "gemini-2.5-flash-lite", "gemini-2.0-flash", GEMINI_PRO_MODEL],
            contents=contents,
            config=types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=ExtractionPayload,
            ),
        )
    finally:
        # Clean up temporary remote Files API uploads to avoid quota buildup
        for ref in uploaded_refs:
            try:
                client.files.delete(name=ref.name)
            except Exception:
                pass
    latency_ms = int((time.perf_counter() - t0) * 1000)
    tin, tout = _extract_tokens(resp)
    payload = ExtractionPayload.model_validate_json(resp.text)

    used_modes = ["Structured JSON"] + media_modes

    step = PipelineStep(
        step="1. Structured Extraction",
        tool=" + ".join(used_modes),
        model=used_model,
        latency_ms=latency_ms,
        status="fallback" if is_fallback else "ok",
        detail=(
            f"{note_prefix}Extracted {len(payload.metrics)} metrics, "
            f"{len(payload.claims)} claims, {len(payload.prior_promises)} promises."
        ),
        tokens_in=tin,
        tokens_out=tout,
    )
    return payload, step


def _run_google_search_grounding(
    client: genai.Client,
    company_name: str,
    ticker: str,
    market: str,
    period: str,
    enable_search: bool,
) -> tuple[GroundingResult, PipelineStep]:
    if not enable_search:
        return (
            GroundingResult(
                enabled=False,
                summary_analyst="External Google Search grounding was skipped for this run.",
                summary_simple="Live web checking was turned off for this run.",
                limitation_note="Enable Web Grounding to cross-check peer trends and recent news.",
            ),
            PipelineStep(
                step="3. Google Search Grounding",
                tool="Google Search Tool",
                model=GEMINI_FLASH_MODEL,
                latency_ms=0,
                status="skipped",
                detail="Disabled by request.",
            ),
        )

    exchange_hint = "NSE/BSE India" if market == "IN" else "NASDAQ/NYSE US"
    prompt = f"""
Check live recent news, analyst reaction, and peer comparisons for:
Company: {company_name} (Ticker: {ticker}, Market: {exchange_hint}, Filing Period: {period}).

Return a concise, neutral verification note covering:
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
    try:
        resp = client.models.generate_content(
            model=GEMINI_FLASH_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        tin, tout = _extract_tokens(resp)
        raw_text = resp.text or ""

        # Parse real grounding sources & queries from Gemini metadata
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

        # Lightweight parsing of labeled sections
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
            "Grounded via live Google Search results — verify original source URLs directly."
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
                tool="Google Search Grounding",
                model=GEMINI_FLASH_MODEL,
                latency_ms=latency_ms,
                status="ok",
                detail=f"Grounded with {len(sources)} source URL(s) and {len(queries_used)} search query(s).",
                tokens_in=tin,
                tokens_out=tout,
            ),
        )
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return (
            GroundingResult(
                enabled=False,
                summary_analyst=f"Search grounding unavailable for this call ({type(exc).__name__}).",
                summary_simple="Could not check live web news right now; analysis continues using filing facts only.",
                limitation_note="External web verification degraded gracefully — filing math remains verified.",
            ),
            PipelineStep(
                step="3. Google Search Grounding",
                tool="Google Search Grounding",
                model=GEMINI_FLASH_MODEL,
                latency_ms=latency_ms,
                status="fallback",
                detail=f"Gracefully skipped ({type(exc).__name__}).",
            ),
        )


def _run_forensic_synthesis(
    client: genai.Client,
    extraction: ExtractionPayload,
    verified_metrics_json: str,
    python_checks_json: str,
    grounding: GroundingResult,
) -> tuple[ForensicSynthesisPayload, PipelineStep]:
    prompt = f"""
You are a senior forensic auditor & moderator running a Bull vs. Bear earnings debate for:
{extraction.company_name} ({extraction.ticker} | {extraction.market} | {extraction.period})

CRITICAL ANTI-HALLUCINATION RULE:
You MUST base ALL numbers strictly on the Python-verified metrics and forensic checks below.
Do NOT invent percentages, quotes, or facts that are not in the input.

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

=== EXTERNAL SEARCH GROUNDING ===
{grounding.summary_analyst}

PRODUCE:
1. kaipo_score (0-100): Higher = cleaner earnings backed by math & cash flow; Lower = spin, divergence, red flags.
2. verdict_label: one of "Clean & Backed", "Mixed Signals", "High Spin Risk", "Red Flag Alert".
3. 4-6 ForensicFlagDraft items (mix of red/amber/green as warranted by evidence):
   - Pair exact executive claim_quote vs Python-verified reality_summary.
   - Include python_formula_used verbatim whenever a formula exists.
   - Write BOTH analyst_explanation AND simple_explanation (zero finance jargon!).
   - Include realistic confidence ("high"/"medium"/"low") and honest limitation_note.
4. Grounded DebateArbiter:
   - 3 sharp bull_points and 3 sharp bear_points (strictly citing verified metrics!).
   - Fair bull_score and bear_score (0-100) + neutral arbiter verdict (analyst + simple).
   - 2 concrete items each for what_proves_bull_wrong and what_proves_bear_wrong.
5. promise_audit: For every prior promise provided, mark status ("kept", "missed", "dropped", "partial", "unverifiable")
   with evidence, simple_explanation, and citation. If none provided, infer 2 verifiable guidance checks if present in claims.
6. data_limitations: 2-4 honest limitations (e.g., single-quarter window, unverified footnotes, non-GAAP definitions, audio unavailable, etc.).
"""
    t0 = time.perf_counter()
    resp, used_model, is_fallback, detail_prefix = _generate_with_fallback(
        client,
        models=[GEMINI_PRO_MODEL, GEMINI_FLASH_MODEL, "gemini-2.5-flash-lite", "gemini-2.0-flash"],
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2,
            response_mime_type="application/json",
            response_schema=ForensicSynthesisPayload,
        ),
    )
    status = "fallback" if is_fallback else "ok"

    latency_ms = int((time.perf_counter() - t0) * 1000)
    tin, tout = _extract_tokens(resp)
    synthesis = ForensicSynthesisPayload.model_validate_json(resp.text)

    step = PipelineStep(
        step="4. Forensic Debate & Synthesis",
        tool="Model Routing + Structured JSON",
        model=used_model,
        latency_ms=latency_ms,
        status=status,
        detail=(
            f"{detail_prefix}Score {synthesis.kaipo_score}/100 ({synthesis.verdict_label}), "
            f"{len(synthesis.flags)} receipt cards, {len(synthesis.promise_audit)} promise audits."
        ),
        tokens_in=tin,
        tokens_out=tout,
    )
    return synthesis, step


def _try_create_context_cache(
    client: genai.Client,
    analysis_id: str,
    full_context: str,
) -> tuple[Optional[str], Optional[int], PipelineStep]:
    """Attempt Gemini Context Caching when filing content is large enough."""
    est_tokens = max(1, len(full_context) // 4)
    t0 = time.perf_counter()
    if est_tokens < 1200:
        # Pad info honestly: short demo filings skip cache cleanly
        return (
            None,
            est_tokens,
            PipelineStep(
                step="5. Context Cache Setup",
                tool="Gemini Context Caching",
                model=GEMINI_FLASH_MODEL,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="skipped",
                detail=f"Filing ~{est_tokens} tokens (below Gemini cache threshold); direct context used for Q&A.",
            ),
        )

    try:
        cache = client.caches.create(
            model=GEMINI_FLASH_MODEL,
            config=types.CreateCachedContentConfig(
                display_name=f"kaipo-{analysis_id[:8]}",
                system_instruction=(
                    "You are KaiPo, a forensic equity research analyst. "
                    "Answer strictly from the cached filing and verified Python math."
                ),
                contents=[full_context],
                ttl="1800s",
            ),
        )
        cache_name = cache.name
        CACHE_STORE[analysis_id] = cache_name
        return (
            cache_name,
            est_tokens,
            PipelineStep(
                step="5. Context Cache Setup",
                tool="Gemini Context Caching",
                model=GEMINI_FLASH_MODEL,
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
                detail=f"Cache not created ({type(exc).__name__}); using standard context for Q&A.",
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
    is_sample: bool = False,
    sample_id: Optional[str] = None,
) -> AnalysisResponse:
    client = _get_client()
    analysis_id = str(uuid.uuid4())
    trace: list[PipelineStep] = []

    # Prepare full text archive for Q&A and Context Caching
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

    # STEP 1: Flash Structured Extraction (Multimodal)
    extraction, step1 = _run_structured_extraction(
        client=client,
        text_blob=text_content,
        pdf_bytes=pdf_bytes,
        prior_pdf_bytes=prior_pdf_bytes,
        audio_bytes=audio_bytes,
        audio_mime=audio_mime,
        market_hint=market_hint,
        ticker_hint=ticker_hint,
    )
    trace.append(step1)

    # STEP 2: Deterministic Python Math Verification + Speaker Hedging Scorecard
    t_py = time.perf_counter()
    verified_metrics = verify_metrics(extraction.metrics)
    python_checks = run_forensic_checks(verified_metrics)
    hedging_scorecard = analyze_hedging_scorecard(
        claims=extraction.claims,
        extra_detected_terms=extraction.hedging_terms_detected,
        raw_text=combined_text,
    )
    py_ms = max(1, int((time.perf_counter() - t_py) * 1000))
    trace.append(
        PipelineStep(
            step="2. Deterministic Math & Hedging Audit",
            tool="Python Verifier + Hedging Analyzer",
            model="deterministic-python",
            latency_ms=py_ms,
            status="ok",
            detail=(
                f"Verified {len(verified_metrics)} metrics, {len(python_checks)} forensic checks "
                f"({sum(1 for c in python_checks if c.severity == 'red')} red, "
                f"{sum(1 for c in python_checks if c.severity == 'amber')} amber), "
                f"hedging score {hedging_scorecard.overall_hedging_score}/100 ({hedging_scorecard.risk_label})."
            ),
        )
    )

    # STEP 3: Google Search Grounding
    grounding, step3 = _run_google_search_grounding(
        client=client,
        company_name=extraction.company_name,
        ticker=extraction.ticker,
        market=extraction.market,
        period=extraction.period,
        enable_search=enable_search,
    )
    trace.append(step3)

    # STEP 4: Pro (w/ Flash fallback) Forensic Synthesis & Bull vs Bear Debate
    verified_metrics_json = json.dumps([m.model_dump() for m in verified_metrics], indent=2)
    python_checks_json = json.dumps([c.model_dump() for c in python_checks], indent=2)
    synthesis, step4 = _run_forensic_synthesis(
        client=client,
        extraction=extraction,
        verified_metrics_json=verified_metrics_json,
        python_checks_json=python_checks_json,
        grounding=grounding,
    )
    trace.append(step4)

    # STEP 5: Context Cache Setup for Follow-Up Q&A
    qa_context = (
        f"{combined_text}\n\n"
        f"=== VERIFIED PYTHON METRICS ===\n{verified_metrics_json}\n\n"
        f"=== PYTHON FORENSIC CHECKS ===\n{python_checks_json}\n"
    )
    cache_name, est_tokens, step5 = _try_create_context_cache(client, analysis_id, qa_context)
    trace.append(step5)

    result = AnalysisResponse(
        analysis_id=analysis_id,
        is_sample=is_sample,
        sample_id=sample_id,
        company_name=extraction.company_name,
        ticker=extraction.ticker,
        market=extraction.market,
        currency=extraction.currency,
        period=extraction.period,
        kaipo_score=synthesis.kaipo_score,
        verdict_label=synthesis.verdict_label,
        headline_analyst=synthesis.headline_analyst,
        headline_simple=synthesis.headline_simple,
        executive_summary_analyst=extraction.executive_summary_analyst,
        executive_summary_simple=extraction.executive_summary_simple,
        metrics=verified_metrics,
        python_checks=python_checks,
        flags=synthesis.flags,
        claims=extraction.claims,
        debate=synthesis.debate,
        promise_audit=synthesis.promise_audit,
        grounding=grounding,
        hedging_terms_detected=extraction.hedging_terms_detected,
        hedging_scorecard=hedging_scorecard,
        data_limitations=synthesis.data_limitations,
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

    prompt = f"""
Answer the user's question about {analysis.company_name} ({analysis.ticker}, {analysis.period}).
If the question involves any math, ratio, sensitivity, or projection, use Python Code Execution to verify it.
Format your response clearly as:
ANALYST: <concise institutional answer citing exact numbers/sections>
SIMPLE: <zero-jargon plain-English explanation in 1-3 sentences>

Question: {question}
"""
    config_kwargs: dict = {"temperature": 0.15}
    if tools:
        config_kwargs["tools"] = tools

    cache_hit = False
    if cache_name:
        config_kwargs["cached_content"] = cache_name
        contents = prompt
        cache_hit = True
    else:
        contents = f"{context_text}\n\n{prompt}"

    t0 = time.perf_counter()
    used_model = GEMINI_FLASH_MODEL
    is_fallback = False
    try:
        resp, used_model, is_fallback, _ = _generate_with_fallback(
            client,
            models=[GEMINI_FLASH_MODEL, "gemini-2.5-flash-lite", "gemini-2.0-flash"],
            contents=contents,
            config=types.GenerateContentConfig(**config_kwargs),
        )
    except Exception:
        # Fallback cleanly if cache expired or unavailable
        cache_hit = False
        config_kwargs.pop("cached_content", None)
        resp, used_model, is_fallback, _ = _generate_with_fallback(
            client,
            models=[GEMINI_FLASH_MODEL, "gemini-2.5-flash-lite", "gemini-2.0-flash"],
            contents=f"{context_text}\n\n{prompt}",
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


def fetch_grounded_earnings_brief(ticker: str) -> str:
    """
    Network-resilient fallback when direct sec.gov connections are blocked on campus/ISP Wi-Fi.
    Uses Gemini + Google Search Grounding to gather the latest public quarterly filing highlights
    with explicit source attribution and honest limitation notes.
    """
    client = _get_client()
    clean = ticker.strip().upper()
    prompt = f"""
Gather the LATEST publicly reported quarterly earnings filing facts for stock ticker: {clean}.

Return a structured text brief containing ONLY publicly verifiable facts found via Google Search:
- Company name, ticker, exchange/market (US or IN), currency (USD or INR), and latest reported quarter/period.
- Table of latest vs prior-year (or prior-quarter) figures: Revenue, Gross Profit (if available), Gross Margin %, Operating Income, Net Income, Diluted EPS, Operating Cash Flow, CapEx, Free Cash Flow, Inventory, Accounts Receivable, Cash & Equivalents, Total Debt, Stock-Based Compensation. Mark unavailable items as N/A — DO NOT guess or invent numbers!
- 3–4 verbatim or closely attributed management remarks/guidance highlights from the latest earnings release/call.
- Any hedging phrases or analyst concerns mentioned in coverage.

Keep units consistent (e.g., all USD M or all INR Cr).
"""
    resp = client.models.generate_content(
        model=GEMINI_FLASH_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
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
        f"[WEB-GROUNDED EARNINGS FALLBACK — DIRECT SEC.GOV UNREACHABLE ON THIS NETWORK]\n"
        f"TICKER: {clean}\n\n"
        f"{text}\n\n"
        f"=== VERIFIED WEB SOURCES ===\n{sources_block}\n\n"
        f"Limitation note: Direct SEC EDGAR download failed (ConnectError/firewall). "
        f"Figures above were gathered via Google Search Grounding; cross-check against the official PDF before trading."
    )


def benchmark_context_cache(
    *,
    analysis_id: str,
    question: str,
) -> CacheBenchmarkResponse:
    """Measure uncached (direct context) vs Gemini Context Cache latency and token usage."""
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

    # 1. Uncached run
    t0 = time.perf_counter()
    uncached_resp, uncached_model, u_fb, _ = _generate_with_fallback(
        client,
        models=[GEMINI_FLASH_MODEL, "gemini-2.5-flash-lite", "gemini-2.0-flash"],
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

    # 2. Cached run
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
    tokens_saved = (
        max(0, u_in - c_in) if u_in is not None and c_in is not None else None
    )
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
