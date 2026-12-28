from __future__ import annotations

import base64
import io
import time
import wave
from typing import Optional

from google import genai
from google.genai import types

from .config import GEMINI_API_KEY, GEMINI_FLASH_MODEL, GEMINI_TTS_MODEL, has_valid_api_key
from .schemas import (
    AnalysisResponse,
    DebateLine,
    DebateScriptPayload,
    PipelineStep,
    VoiceDebateResponse,
)


def _pcm_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 24000, channels: int = 1) -> bytes:
    """Wrap raw 16-bit PCM audio returned by Gemini TTS into a playable WAV buffer."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit PCM
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _extract_audio_bytes(response) -> Optional[tuple[bytes, str]]:
    candidates = getattr(response, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        for part in getattr(content, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            if inline and getattr(inline, "data", None):
                data = inline.data
                mime = (getattr(inline, "mime_type", None) or "audio/L16").lower()
                if isinstance(data, str):
                    data = base64.b64decode(data)
                if "wav" in mime:
                    return data, "audio/wav"
                if "mp3" in mime or "mpeg" in mime:
                    return data, "audio/mp3"
                # Default: raw PCM -> WAV
                return _pcm_to_wav_bytes(data, sample_rate=24000), "audio/wav"
    return None


def generate_voice_debate(
    analysis: AnalysisResponse,
    use_tts: bool = True,
) -> VoiceDebateResponse:
    """
    Generate a punchy ~45-second Bull vs. Bear trading-floor debate script
    strictly grounded in KaiPo's verified metrics — and synthesize real
    multi-speaker WAV audio via Gemini TTS (with script-only fallback).
    """
    if not has_valid_api_key():
        raise RuntimeError(
            "GEMINI_API_KEY is missing or placeholder in .env. Add your key to generate the voice debate."
        )

    client = genai.Client(api_key=GEMINI_API_KEY)
    trace: list[PipelineStep] = []

    # 1. Script the grounded Bull vs. Bear debate via Flash Structured Outputs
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
    script_resp = client.models.generate_content(
        model=GEMINI_FLASH_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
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
            model=GEMINI_FLASH_MODEL,
            latency_ms=script_ms,
            status="ok",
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

    # 2. Synthesize real multi-speaker audio with Gemini TTS (graceful fallback!)
    dialogue_text = "Perform this energetic, natural trading-floor debate between Bull and Bear:\n\n" + "\n".join(
        f"{line.speaker}: {line.text}" for line in script.lines if line.speaker in {"Bull", "Bear"}
    )
    arbiter_lines = [line.text for line in script.lines if line.speaker == "Arbiter"]
    if arbiter_lines:
        dialogue_text += f"\nBull: To wrap up neutrally — {arbiter_lines[0]}"

    t1 = time.perf_counter()
    try:
        tts_resp = client.models.generate_content(
            model=GEMINI_TTS_MODEL,
            contents=dialogue_text,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                        speaker_voice_configs=[
                            types.SpeakerVoiceConfig(
                                speaker="Bull",
                                voice_config=types.VoiceConfig(
                                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
                                ),
                            ),
                            types.SpeakerVoiceConfig(
                                speaker="Bear",
                                voice_config=types.VoiceConfig(
                                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Charon")
                                ),
                            ),
                        ]
                    )
                ),
            ),
        )
        tts_ms = int((time.perf_counter() - t1) * 1000)
        extracted = _extract_audio_bytes(tts_resp)
        if not extracted:
            raise RuntimeError("Gemini TTS returned no audio bytes.")

        audio_bytes, audio_mime = extracted
        audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
        trace.append(
            PipelineStep(
                step="Voice Debate · Audio Synthesis",
                tool="Gemini Multi-Speaker TTS",
                model=GEMINI_TTS_MODEL,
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
            tts_model=GEMINI_TTS_MODEL,
            note="Synthesized via Gemini multi-speaker TTS (Bull: Kore, Bear: Charon).",
            pipeline_trace=trace,
        )
    except Exception as exc:
        tts_ms = int((time.perf_counter() - t1) * 1000)
        trace.append(
            PipelineStep(
                step="Voice Debate · Audio Synthesis",
                tool="Gemini Multi-Speaker TTS",
                model=GEMINI_TTS_MODEL,
                latency_ms=tts_ms,
                status="fallback",
                detail=f"TTS unavailable ({type(exc).__name__}); returning script for browser voice fallback.",
            )
        )
        return VoiceDebateResponse(
            analysis_id=analysis.analysis_id,
            title=script.title,
            lines=script.lines,
            audio_base64=None,
            tts_status="script_only",
            tts_model=GEMINI_TTS_MODEL,
            note=f"Gemini TTS unavailable ({type(exc).__name__}). Use built-in two-voice Browser Playback!",
            pipeline_trace=trace,
        )
