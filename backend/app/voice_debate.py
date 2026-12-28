from __future__ import annotations

import base64
import time

from google.genai import types

from .config import GEMINI_EXTRACTION_MODEL, GEMINI_TTS_API_VERSION, GEMINI_TTS_MODEL
from .gemini_pipeline import (
    ANTI_BIAS_SYSTEM_INSTRUCTION,
    GENERAL_MODEL_FALLBACKS,
    _format_api_error,
    _generate_with_fallback,
    _get_client,
    synthesize_multispeaker_tts,
)
from .schemas import (
    AnalysisResponse,
    DebateScriptPayload,
    PipelineStep,
    VoiceDebateResponse,
)


def generate_voice_debate(
    analysis: AnalysisResponse,
    use_tts: bool = True,
) -> VoiceDebateResponse:
    """
    Generate a punchy ~45-second Bull vs. Bear trading-floor debate script
    strictly grounded in KaiPo's verified metrics — and synthesize real
    multi-speaker WAV audio via the shared v1beta Gemini TTS helper (with script-only fallback).
    """
    client = _get_client()
    trace: list[PipelineStep] = []

    bull_summary = "\n".join(
        f"- {p.headline} ({p.supporting_metric}): {p.simple_takeaway}"
        for p in analysis.debate.bull_points
    )
    bear_summary = "\n".join(
        f"- {p.headline} ({p.supporting_metric}): {p.simple_takeaway}"
        for p in analysis.debate.bear_points
    )
    prompt = f"""
Write a crisp, high-energy, 40-to-55-second spoken trading-floor debate about:
{analysis.company_name} ({analysis.ticker}, {analysis.period}, Health Score: {f'{analysis.kaipo_score}/100' if analysis.kaipo_score is not None else 'Not enough data'}).

BULL FACTS (use ONLY these):
{bull_summary}

BEAR FACTS (use ONLY these):
{bear_summary}

VERDICT: {analysis.debate.verdict_simple}

RULES:
- Exactly 6 short, punchy lines alternating: Bull, Bear, Bull, Bear, Bull, Bear — OR 7 lines ending with Arbiter.
- Every line must be 1–2 spoken sentences (under 35 words) so the whole audio feels snappy on stage!
- Sound like smart, energetic analysts debating live—cite exact verified numbers, zero jargon overload.
- Do NOT invent numbers, stock targets, or financial advice.
"""
    t0 = time.perf_counter()
    script_resp, script_model, s_fb, _ = _generate_with_fallback(
        client,
        models=GENERAL_MODEL_FALLBACKS or [GEMINI_EXTRACTION_MODEL],
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=ANTI_BIAS_SYSTEM_INSTRUCTION,
            temperature=0.4,
            response_mime_type="application/json",
            response_schema=DebateScriptPayload,
        ),
    )
    script_ms = int((time.perf_counter() - t0) * 1000)
    script = DebateScriptPayload.model_validate_json(script_resp.text)
    trace.append(
        PipelineStep(
            step="Voice Debate · Script",
            tool="Structured JSON Dialogue",
            model=script_model,
            latency_ms=script_ms,
            status="fallback" if s_fb else "ok",
            detail=f"Generated {len(script.lines)}-line grounded Bull/Bear debate script.",
        )
    )

    if not use_tts:
        return VoiceDebateResponse(
            analysis_id=analysis.analysis_id,
            title=script.title,
            lines=script.lines,
            audio_base64=None,
            tts_status="script_only",
            note="Script generated (Gemini TTS skipped by toggle). Use Browser Voice Playback.",
            pipeline_trace=trace,
        )

    dialogue_turns: list[tuple[str, str]] = [
        (line.speaker, line.text) for line in script.lines if line.speaker in {"Bull", "Bear"}
    ]
    arbiter_lines = [line.text for line in script.lines if line.speaker == "Arbiter"]
    if arbiter_lines:
        dialogue_turns.append(("Bull", f"To wrap up neutrally — {arbiter_lines[0]}"))

    t1 = time.perf_counter()
    try:
        audio_bytes, audio_mime, tts_model_used, tts_ms = synthesize_multispeaker_tts(
            dialogue_turns,
            bull_voice="Puck",
            bear_voice="Kore",
        )
        audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
        trace.append(
            PipelineStep(
                step="Voice Debate · Audio Synthesis",
                tool=f"Gemini Multi-Speaker TTS ({GEMINI_TTS_API_VERSION})",
                model=tts_model_used,
                latency_ms=tts_ms,
                status="ok",
                detail=f"Synthesized {len(audio_bytes) // 1024} KB multi-speaker debate audio ({audio_mime}).",
            )
        )
        return VoiceDebateResponse(
            analysis_id=analysis.analysis_id,
            title=script.title,
            lines=script.lines,
            audio_base64=audio_b64,
            audio_mime=audio_mime,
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
                step="Voice Debate · Audio Synthesis",
                tool=f"Gemini Multi-Speaker TTS ({GEMINI_TTS_API_VERSION})",
                model=GEMINI_TTS_MODEL,
                latency_ms=tts_ms,
                status="fallback",
                detail=f"TTS failed ({err_detail}); returning script for browser voice fallback.",
            )
        )
        return VoiceDebateResponse(
            analysis_id=analysis.analysis_id,
            title=script.title,
            lines=script.lines,
            audio_base64=None,
            tts_status="script_only",
            tts_model=GEMINI_TTS_MODEL,
            note=f"Gemini TTS unavailable ({err_detail}). Use built-in two-voice Browser Playback!",
            pipeline_trace=trace,
        )
