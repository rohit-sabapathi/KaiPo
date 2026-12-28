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
from .schemas import (
    AnalysisResponse,
    AskResponse,
    ExtractionPayload,
    ForensicSynthesisPayload,
    GroundingResult,
    GroundingSource,
    PipelineStep,
)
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


def _build_content_parts(
    text_blob: str,
    pdf_bytes: Optional[bytes] = None,
    pdf_label: str = "Current Filing",
    prior_pdf_bytes: Optional[bytes] = None,
    audio_bytes: Optional[bytes] = None,
    audio_mime: Optional[str] = None,
    prompt_text: str = "",
) -> list:
    parts: list = []
    if prompt_text:
        parts.append(prompt_text)
    if text_blob:
        parts.append(text_blob)
    if pdf_bytes and len(pdf_bytes) <= 18 * 1024 * 1024:
        parts.append(f"\n--- Attached Multimodal PDF ({pdf_label}) ---")
        parts.append(types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"))
    if prior_pdf_bytes and len(prior_pdf_bytes) <= 12 * 1024 * 1024:
        parts.append("\n--- Attached Multimodal PDF (Prior Quarter Reference) ---")
        parts.append(types.Part.from_bytes(data=prior_pdf_bytes, mime_type="application/pdf"))
    if audio_bytes and audio_mime and len(audio_bytes) <= 18 * 1024 * 1024:
        parts.append(
            "\n--- Attached Earnings Call Audio (listen for tone, confidence shifts, hesitation, and hedging) ---"
        )
        parts.append(types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime))
    return parts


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
3. Capture exact current_value and prior_value in the same unit (e.g. 'USD M' or 'INR Cr').
4. Quote 4-8 specific executive claims verbatim with speaker, topic, tone, and section/page location.
5. Detect any prior-quarter promises or guidance targets mentioned so we can audit whether they were kept.
6. List notable hedging/evasive buzzwords (e.g., "dynamic environment", "timing shift", "transient headwinds").
7. Provide BOTH executive_summary_analyst (institutional language) AND executive_summary_simple
   (zero-jargon plain English a high-school student can understand).
8. If earnings call audio is attached, set has_audio_tone_signals=true and include tone observations.
"""
    t0 = time.perf_counter()
    contents = _build_content_parts(
        text_blob=text_blob,
        pdf_bytes=pdf_bytes,
        prior_pdf_bytes=prior_pdf_bytes,
        audio_bytes=audio_bytes,
        audio_mime=audio_mime,
        prompt_text=prompt,
    )
    resp = client.models.generate_content(
        model=GEMINI_FLASH_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            temperature=0.1,
            response_mime_type="application/json",
            response_schema=ExtractionPayload,
        ),
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)
    tin, tout = _extract_tokens(resp)
    payload = ExtractionPayload.model_validate_json(resp.text)

    used_modes = ["Structured JSON"]
    if pdf_bytes:
        used_modes.append("Native PDF")
    if audio_bytes:
        used_modes.append("Native Audio")
    if prior_pdf_bytes:
        used_modes.append("Dual-Quarter")

    step = PipelineStep(
        step="1. Structured Extraction",
        tool=" + ".join(used_modes),
        model=GEMINI_FLASH_MODEL,
        latency_ms=latency_ms,
        status="ok",
        detail=f"Extracted {len(payload.metrics)} metrics, {len(payload.claims)} claims, {len(payload.prior_promises)} promises.",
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
    used_model = GEMINI_PRO_MODEL
    status = "ok"
    detail_prefix = ""

    def _call(model_name: str):
        return client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=ForensicSynthesisPayload,
            ),
        )

    try:
        resp = _call(GEMINI_PRO_MODEL)
    except Exception as pro_exc:
        # Automatic graceful fallback to Flash if Pro is rate-limited or unavailable
        used_model = GEMINI_FLASH_MODEL
        status = "fallback"
        detail_prefix = f"Pro fallback ({type(pro_exc).__name__}) → "
        resp = _call(GEMINI_FLASH_MODEL)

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

    # STEP 2: Deterministic Python Math Verification
    t_py = time.perf_counter()
    verified_metrics = verify_metrics(extraction.metrics)
    python_checks = run_forensic_checks(verified_metrics)
    py_ms = max(1, int((time.perf_counter() - t_py) * 1000))
    trace.append(
        PipelineStep(
            step="2. Deterministic Math Audit",
            tool="Python Verifier Engine",
            model="deterministic-python",
            latency_ms=py_ms,
            status="ok",
            detail=(
                f"Verified {len(verified_metrics)} metrics & ran {len(python_checks)} forensic ratio checks "
                f"({sum(1 for c in python_checks if c.severity == 'red')} red, "
                f"{sum(1 for c in python_checks if c.severity == 'amber')} amber)."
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
    try:
        resp = client.models.generate_content(
            model=GEMINI_FLASH_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(**config_kwargs),
        )
    except Exception:
        # Fallback cleanly if cache expired
        cache_hit = False
        config_kwargs.pop("cached_content", None)
        resp = client.models.generate_content(
            model=GEMINI_FLASH_MODEL,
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
        model=GEMINI_FLASH_MODEL,
        latency_ms=latency_ms,
        status="cached" if cache_hit else "ok",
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
        model=GEMINI_FLASH_MODEL,
        pipeline_trace=[trace_step],
    )
