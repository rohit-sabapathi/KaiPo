from __future__ import annotations

from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .allocator import allocate_portfolio
from .config import (
    CORS_ORIGINS,
    GEMINI_FLASH_MODEL,
    GEMINI_PRO_MODEL,
    get_api_key_pool,
    has_valid_api_key,
)
from .gemini_pipeline import (
    ANALYSES_STORE,
    ask_filing,
    benchmark_context_cache,
    fetch_grounded_earnings_brief,
    generate_debate_audio,
    run_full_analysis,
)
from .live_data import fetch_sec_filing_text, fetch_sec_xbrl_summary, lookup_ticker
from .samples import list_samples, load_sample_content
from .snapshots import list_snapshots, load_snapshot, save_snapshot
from .voice_debate import generate_voice_debate
from .schemas import (
    AllocationRequest,
    AllocationResponse,
    AnalysisResponse,
    AskRequest,
    AskResponse,
    CacheBenchmarkRequest,
    CacheBenchmarkResponse,
    DebateAudioResponse,
    LiveTickerResponse,
    SecUrlAnalyzeRequest,
    VoiceDebateRequest,
    VoiceDebateResponse,
)

app = FastAPI(
    title="KaiPo API",
    description="US & India Earnings & Filing Forensics Engine powered by Google Gemini API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "KaiPo",
        "gemini_key_configured": has_valid_api_key(),
        "gemini_keys_configured": len(get_api_key_pool()),
        "flash_model": GEMINI_FLASH_MODEL,
        "pro_model": GEMINI_PRO_MODEL,
    }


@app.get("/api/samples")
def get_samples():
    return {"samples": list_samples()}


@app.get("/api/ticker/{ticker}", response_model=LiveTickerResponse)
async def get_ticker(ticker: str):
    return await lookup_ticker(ticker)


@app.get("/api/analyses/{analysis_id}", response_model=AnalysisResponse)
def get_analysis(analysis_id: str):
    if analysis_id not in ANALYSES_STORE:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return ANALYSES_STORE[analysis_id]


@app.post("/api/analyze/sample/{sample_id}", response_model=AnalysisResponse)
def analyze_sample(
    sample_id: str,
    enable_search: bool = True,
    include_analyst_view: bool = True,
    use_extraction_cache: bool = True,
    use_snapshot_fallback: bool = True,
):
    try:
        meta, text_content, pdf_bytes = load_sample_content(sample_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    try:
        return run_full_analysis(
            text_content=text_content or "",
            pdf_bytes=pdf_bytes,
            market_hint=meta.market,
            ticker_hint=meta.ticker,
            enable_search=enable_search,
            include_analyst_view=include_analyst_view,
            use_extraction_cache=use_extraction_cache,
            is_sample=True,
            sample_id=meta.sample_id,
        )
    except RuntimeError as exc:
        if use_snapshot_fallback:
            snap = load_snapshot(sample_id, reason=str(exc))
            if snap:
                ANALYSES_STORE[snap.analysis_id] = snap
                return snap
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        if use_snapshot_fallback:
            snap = load_snapshot(sample_id, reason=type(exc).__name__)
            if snap:
                ANALYSES_STORE[snap.analysis_id] = snap
                return snap
        raise HTTPException(
            status_code=500, detail=f"Analysis failed: {type(exc).__name__}: {exc}"
        ) from exc


@app.post("/api/analyze/sec-url", response_model=AnalysisResponse)
async def analyze_sec_url(req: SecUrlAnalyzeRequest):
    ticker_clean = req.ticker.strip().upper() if req.ticker else None
    market_hint = (
        "IN" if ticker_clean and (ticker_clean.endswith(".NS") or ticker_clean.endswith(".BO")) else "US"
    )
    filing_text = ""
    try:
        filing_text = await fetch_sec_filing_text(
            req.url,
            ticker_fallback=ticker_clean,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as sec_exc:
        # Campus/ISP firewall fallback: pull latest public earnings facts via Gemini Search Grounding
        if ticker_clean:
            try:
                filing_text = fetch_grounded_earnings_brief(ticker_clean)
            except Exception as g_exc:
                g_msg = str(g_exc)
                quota_note = (
                    " (Google Search Grounding quota/tier limit hit — enable billing in Google AI Studio for web fallback.)"
                    if "429" in g_msg or "RESOURCE_EXHAUSTED" in g_msg.upper()
                    else ""
                )
                raise HTTPException(
                    status_code=502,
                    detail=(
                        f"SEC EDGAR failed: {sec_exc} | "
                        f"Search Grounding fallback also failed ({type(g_exc).__name__}: {g_msg}){quota_note} "
                        f"Please retry or upload the filing PDF directly."
                    ),
                ) from g_exc
        else:
            raise HTTPException(status_code=502, detail=str(sec_exc)) from sec_exc

    # If the user selected a governance/event-only 8-K (e.g. Item 5.07 shareholder votes) lacking
    # financial tables, transparently append official audited SEC EDGAR XBRL facts so scoring runs.
    if ticker_clean and market_hint == "US":
        low = filing_text.lower()
        has_fin_table = any(
            kw in low
            for kw in (
                "statements of income",
                "statements of operations",
                "balance sheet",
                "cash flows",
                "total revenue",
                "companyfacts",
                "revenue from operations",
            )
        )
        is_event_8k = ("form 8-k" in low or "8k.htm" in req.url.lower() or "item 5.07" in low) and not has_fin_table
        is_truncated = "[truncated to " in low
        if is_event_8k or is_truncated:
            try:
                xbrl_supplement = await fetch_sec_xbrl_summary(ticker_clean)
                reason_note = (
                    "The selected Form 8-K appears to be an event/governance filing without full financial statements."
                    if is_event_8k
                    else "The downloaded SEC HTML filing was truncated for speed; supplemental XBRL facts preserve balance-sheet/cash-flow metrics."
                )
                filing_text = (
                    filing_text
                    + "\n\n=== SUPPLEMENTAL AUDITED SEC EDGAR XBRL FACTS (LATEST 10-Q/10-K) ===\n"
                    f"Note: {reason_note} Official audited SEC XBRL facts from the latest 10-Q/10-K are appended below.\n\n"
                    + xbrl_supplement
                )
            except Exception:
                pass

    try:
        return run_full_analysis(
            text_content=filing_text,
            market_hint=market_hint,
            ticker_hint=ticker_clean,
            enable_search=req.enable_search,
            include_analyst_view=req.include_analyst_view,
            is_sample=False,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Analysis failed: {type(exc).__name__}: {exc}"
        ) from exc


@app.post("/api/analyze/upload", response_model=AnalysisResponse)
async def analyze_upload(
    filing: UploadFile = File(...),
    prior_filing: Optional[UploadFile] = File(default=None),
    audio: Optional[UploadFile] = File(default=None),
    market: Optional[str] = Form(default=""),
    ticker: Optional[str] = Form(default=""),
    enable_search: bool = Form(default=True),
    include_analyst_view: bool = Form(default=True),
    use_extraction_cache: bool = Form(default=True),
):
    allowed_pdf = filing.content_type == "application/pdf" or (
        filing.filename or ""
    ).lower().endswith(".pdf")
    raw_bytes = await filing.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded filing is empty.")

    text_content = ""
    pdf_bytes: Optional[bytes] = None
    if allowed_pdf:
        pdf_bytes = raw_bytes
    else:
        try:
            text_content = raw_bytes.decode("utf-8", errors="replace")
        except Exception as exc:
            raise HTTPException(
                status_code=400, detail="Could not read uploaded file as PDF or UTF-8 text."
            ) from exc

    prior_pdf_bytes: Optional[bytes] = None
    if prior_filing and prior_filing.filename:
        pbytes = await prior_filing.read()
        if pbytes:
            if prior_filing.content_type == "application/pdf" or prior_filing.filename.lower().endswith(".pdf"):
                prior_pdf_bytes = pbytes
            else:
                text_content += "\n\n=== PRIOR QUARTER FILING ===\n" + pbytes.decode(
                    "utf-8", errors="replace"
                )

    audio_bytes: Optional[bytes] = None
    audio_mime: Optional[str] = None
    if audio and audio.filename:
        abytes = await audio.read()
        if abytes:
            audio_bytes = abytes
            name_l = audio.filename.lower()
            if name_l.endswith(".mp3"):
                audio_mime = "audio/mp3"
            elif name_l.endswith(".wav"):
                audio_mime = "audio/wav"
            elif name_l.endswith(".m4a"):
                audio_mime = "audio/mp4"
            elif name_l.endswith(".ogg"):
                audio_mime = "audio/ogg"
            else:
                audio_mime = audio.content_type or "audio/mp3"

    try:
        return run_full_analysis(
            text_content=text_content,
            pdf_bytes=pdf_bytes,
            prior_pdf_bytes=prior_pdf_bytes,
            audio_bytes=audio_bytes,
            audio_mime=audio_mime,
            market_hint=market.strip().upper() if market else None,
            ticker_hint=ticker.strip().upper() if ticker else None,
            enable_search=enable_search,
            include_analyst_view=include_analyst_view,
            use_extraction_cache=use_extraction_cache,
            is_sample=False,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Analysis failed: {type(exc).__name__}: {exc}"
        ) from exc


@app.post("/api/ask", response_model=AskResponse)
def post_ask(req: AskRequest):
    try:
        return ask_filing(
            analysis_id=req.analysis_id,
            question=req.question,
            use_cache=req.use_cache,
            use_code_execution=req.use_code_execution,
            use_search=req.use_search,
            debate_turn_index=req.debate_turn_index,
            debate_speaker=req.debate_speaker,
            debate_turn_text=req.debate_turn_text,
            debate_cited_ref=req.debate_cited_ref,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Q&A failed: {type(exc).__name__}: {exc}"
        ) from exc


@app.post("/api/benchmark/cache", response_model=CacheBenchmarkResponse)
def post_benchmark_cache(req: CacheBenchmarkRequest):
    try:
        return benchmark_context_cache(
            analysis_id=req.analysis_id,
            question=req.question,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Benchmark failed: {type(exc).__name__}: {exc}"
        ) from exc


@app.get("/api/snapshots")
def get_snapshots():
    return {"snapshots": list_snapshots()}


@app.post("/api/snapshots/save/{analysis_id}")
def post_save_snapshot(analysis_id: str, sample_id: Optional[str] = None):
    if analysis_id not in ANALYSES_STORE:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    path = save_snapshot(ANALYSES_STORE[analysis_id], sample_id=sample_id)
    return {"status": "saved", "snapshot_file": path.name, "sample_id": path.stem}


@app.post("/api/allocate", response_model=AllocationResponse)
async def post_allocate(req: AllocationRequest):
    try:
        return await allocate_portfolio(req)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Portfolio allocation failed: {type(exc).__name__}: {exc}"
        ) from exc


@app.post("/api/debate/audio/{analysis_id}", response_model=DebateAudioResponse)
def post_debate_audio_by_id(analysis_id: str):
    if analysis_id not in ANALYSES_STORE:
        raise HTTPException(status_code=404, detail="Analysis session not found.")
    try:
        return generate_debate_audio(ANALYSES_STORE[analysis_id].model_dump())
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Debate audio generation failed: {type(exc).__name__}: {exc}"
        ) from exc


@app.post("/api/debate/audio", response_model=VoiceDebateResponse)
def post_voice_debate(req: VoiceDebateRequest):
    if req.analysis_id not in ANALYSES_STORE:
        raise HTTPException(status_code=404, detail="Analysis session not found.")
    try:
        return generate_voice_debate(ANALYSES_STORE[req.analysis_id], use_tts=req.use_tts)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Voice debate failed: {type(exc).__name__}: {exc}"
        ) from exc
