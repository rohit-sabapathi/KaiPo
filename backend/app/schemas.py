from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class PipelineStep(BaseModel):
    step: str
    tool: str
    model: str = "deterministic-python"
    latency_ms: int
    status: Literal["ok", "cached", "fallback", "skipped", "error"]
    detail: str
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None


class FinancialMetricRaw(BaseModel):
    key: str = Field(
        description=(
            "Normalized key such as revenue, gross_profit, operating_income, net_income, "
            "operating_cash_flow, capex, free_cash_flow, inventory, accounts_receivable, "
            "cash_and_equivalents, total_debt, eps, gross_margin_pct, guidance_revenue, "
            "deferred_revenue, sbc, or custom snake_case key."
        )
    )
    label: str
    current_value: Optional[float] = None
    prior_value: Optional[float] = None
    unit: str = Field(description="e.g. 'USD M', 'INR Cr', 'USD/share', 'INR/share', '%'")
    period_label: str = Field(default="Current vs Prior")
    source_section: str = Field(default="Income Statement / MD&A")


class ExecutiveClaim(BaseModel):
    speaker: str
    quote: str
    topic: Literal["demand", "margins", "cash_flow", "guidance", "inventory", "debt", "ai_growth", "risk", "other"]
    tone: Literal["bullish", "cautious", "defensive", "evasive", "neutral"]
    location: str = Field(default="Prepared Remarks")


class PriorPromise(BaseModel):
    promise: str
    source_quarter: str
    metric_key: Optional[str] = None
    target_description: str = ""


class ExtractionPayload(BaseModel):
    company_name: str
    ticker: str
    market: Literal["US", "IN"]
    currency: str = Field(description="USD or INR")
    period: str
    executive_summary_analyst: str
    executive_summary_simple: str
    metrics: list[FinancialMetricRaw]
    claims: list[ExecutiveClaim]
    prior_promises: list[PriorPromise] = Field(default_factory=list)
    hedging_terms_detected: list[str] = Field(default_factory=list)
    has_audio_tone_signals: bool = False


class VerifiedMetric(BaseModel):
    key: str
    label: str
    current_value: Optional[float] = None
    prior_value: Optional[float] = None
    unit: str
    delta_abs: Optional[float] = None
    delta_pct: Optional[float] = None
    period_label: str
    source_section: str
    formula: str
    verified_by_python: bool = True
    signal: Literal["positive", "negative", "neutral", "warning"] = "neutral"


class ForensicCheckResult(BaseModel):
    check_id: str
    title: str
    severity: Literal["red", "amber", "green"]
    metric_summary: str
    formula: str
    simple_note: str
    analyst_note: str
    verified_by_python: bool = True


class ForensicFlagDraft(BaseModel):
    severity: Literal["red", "amber", "green"]
    title: str
    category: Literal["narrative_vs_math", "cash_quality", "working_capital", "guidance", "evasion", "margin", "debt", "strength"]
    claim_quote: str
    claim_location: str
    reality_summary: str
    python_formula_used: str = ""
    analyst_explanation: str
    simple_explanation: str
    confidence: Literal["high", "medium", "low"]
    limitation_note: str


class DebatePoint(BaseModel):
    headline: str
    evidence: str
    supporting_metric: str
    simple_takeaway: str


class DebateArbiter(BaseModel):
    bull_score: int = Field(ge=0, le=100)
    bear_score: int = Field(ge=0, le=100)
    verdict_analyst: str
    verdict_simple: str
    what_proves_bull_wrong: list[str]
    what_proves_bear_wrong: list[str]
    bull_points: list[DebatePoint]
    bear_points: list[DebatePoint]


class PromiseAuditItem(BaseModel):
    promise: str
    source_quarter: str
    status: Literal["kept", "missed", "dropped", "partial", "unverifiable"]
    evidence: str
    simple_explanation: str
    citation: str


class ForensicSynthesisPayload(BaseModel):
    kaipo_score: int = Field(ge=0, le=100, description="0 = heavy spin/red flags, 100 = clean & backed by math")
    verdict_label: Literal["Clean & Backed", "Mixed Signals", "High Spin Risk", "Red Flag Alert"]
    headline_analyst: str
    headline_simple: str
    flags: list[ForensicFlagDraft]
    debate: DebateArbiter
    promise_audit: list[PromiseAuditItem] = Field(default_factory=list)
    data_limitations: list[str] = Field(default_factory=list)


class GroundingSource(BaseModel):
    title: str
    url: str


class GroundingResult(BaseModel):
    enabled: bool
    summary_analyst: str
    summary_simple: str
    peer_signals: list[str] = Field(default_factory=list)
    sources: list[GroundingSource] = Field(default_factory=list)
    queries_used: list[str] = Field(default_factory=list)
    limitation_note: str = ""


class SpeakerHedgingScore(BaseModel):
    speaker: str
    total_claims: int
    hedging_hits: int
    evasive_count: int
    defensive_count: int
    bullish_count: int
    cautious_count: int
    hedging_score: int = Field(ge=0, le=100)
    matched_terms: list[str] = Field(default_factory=list)


class EvasiveExchange(BaseModel):
    speaker: str
    location: str
    quote: str
    tone: str
    matched_terms: list[str] = Field(default_factory=list)
    reason: str


class HedgingScorecard(BaseModel):
    overall_hedging_score: int = Field(ge=0, le=100)
    risk_label: Literal["Direct & Specific", "Moderate Spin", "High Hedging"]
    speaker_scores: list[SpeakerHedgingScore] = Field(default_factory=list)
    evasive_exchanges: list[EvasiveExchange] = Field(default_factory=list)
    ceo_cfo_tone_gap: Optional[str] = None
    total_buzzword_hits: int = 0
    analyst_summary: str
    simple_summary: str


class DebateLine(BaseModel):
    speaker: Literal["Bull", "Bear", "Arbiter"]
    text: str


class DebateScriptPayload(BaseModel):
    title: str
    lines: list[DebateLine]


class VoiceDebateRequest(BaseModel):
    analysis_id: str
    use_tts: bool = True


class VoiceDebateResponse(BaseModel):
    analysis_id: str
    title: str
    lines: list[DebateLine]
    audio_base64: Optional[str] = None
    audio_mime: str = "audio/wav"
    tts_status: Literal["gemini_tts", "script_only"]
    tts_model: Optional[str] = None
    note: str
    pipeline_trace: list[PipelineStep] = Field(default_factory=list)


class AnalysisResponse(BaseModel):
    analysis_id: str
    is_sample: bool = False
    sample_id: Optional[str] = None
    is_fallback_snapshot: bool = False
    snapshot_saved_at: Optional[str] = None
    company_name: str
    ticker: str
    market: Literal["US", "IN"]
    currency: str
    period: str
    kaipo_score: int
    verdict_label: str
    headline_analyst: str
    headline_simple: str
    executive_summary_analyst: str
    executive_summary_simple: str
    metrics: list[VerifiedMetric]
    python_checks: list[ForensicCheckResult]
    flags: list[ForensicFlagDraft]
    claims: list[ExecutiveClaim]
    debate: DebateArbiter
    promise_audit: list[PromiseAuditItem]
    grounding: GroundingResult
    hedging_terms_detected: list[str]
    hedging_scorecard: Optional[HedgingScorecard] = None
    data_limitations: list[str]
    pipeline_trace: list[PipelineStep]
    cache_available: bool = False
    cache_name: Optional[str] = None
    cache_token_estimate: Optional[int] = None
    generated_at: str
    disclaimer: str = (
        "KaiPo is an AI-assisted forensic research tool built for hackathon demonstration. "
        "It does not constitute financial, investment, legal, or trading advice."
    )


class AskRequest(BaseModel):
    analysis_id: str
    question: str
    use_cache: bool = True
    use_code_execution: bool = True
    use_search: bool = False


class AskResponse(BaseModel):
    answer_analyst: str
    answer_simple: str
    python_code: Optional[str] = None
    python_output: Optional[str] = None
    sources: list[GroundingSource] = Field(default_factory=list)
    cache_hit: bool = False
    latency_ms: int
    model: str
    pipeline_trace: list[PipelineStep]


class LiveTickerResponse(BaseModel):
    ticker: str
    market: Literal["US", "IN"]
    company_name: Optional[str] = None
    cik: Optional[str] = None
    latest_filings: list[dict] = Field(default_factory=list)
    note: str


class SecUrlAnalyzeRequest(BaseModel):
    url: str
    ticker: Optional[str] = None
    enable_search: bool = True


class CacheBenchmarkRequest(BaseModel):
    analysis_id: str
    question: str = (
        "Summarize the top 3 financial divergences or risks strictly using the verified numbers."
    )


class CacheBenchmarkResponse(BaseModel):
    analysis_id: str
    cache_available: bool
    question: str
    uncached_ms: int
    cached_ms: Optional[int] = None
    speedup_pct: Optional[float] = None
    uncached_tokens_in: Optional[int] = None
    cached_tokens_in: Optional[int] = None
    tokens_saved: Optional[int] = None
    model: str
    note: str
    pipeline_trace: list[PipelineStep] = Field(default_factory=list)
