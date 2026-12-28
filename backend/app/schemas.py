from __future__ import annotations

from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field


class MetricKey(str, Enum):
    """Fixed list of normalized metric keys covering both US (GAAP) and Indian (Ind-AS) filings."""
    revenue = "revenue"
    gross_profit = "gross_profit"
    gross_margin_pct = "gross_margin_pct"
    operating_income = "operating_income"
    operating_margin_pct = "operating_margin_pct"
    exceptional_items = "exceptional_items"
    net_income = "net_income"
    operating_cash_flow = "operating_cash_flow"
    capex = "capex"
    free_cash_flow = "free_cash_flow"
    inventory = "inventory"
    accounts_receivable = "accounts_receivable"
    cash_and_equivalents = "cash_and_equivalents"
    total_debt = "total_debt"
    eps = "eps"
    deferred_revenue = "deferred_revenue"
    sbc = "sbc"
    guidance_revenue = "guidance_revenue"


SectorType = Literal[
    "it_services",
    "saas",
    "retail",
    "manufacturing_ev",
    "consumer",
    "banks_nbfc",
    "general",
]

BasisType = Literal["consolidated", "standalone"]
CheckStatus = Literal["green", "amber", "red", "not_applicable", "missing_data"]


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
    key: MetricKey = Field(
        description=(
            "Fixed metric key enum. US / Indian line-item equivalents: "
            "revenue = Total Revenue / Revenue from Operations; "
            "gross_profit = Gross Profit / Revenue minus COGS; "
            "gross_margin_pct = Gross Margin %; "
            "operating_income = Operating Income / EBIT / Profit before exceptional items and tax (or EBIT including exceptional if indicated); "
            "operating_margin_pct = Operating Margin % / EBIT Margin %; "
            "exceptional_items = Exceptional Items / One-off Restructuring, Settlement, Impairment, or Asset Sale Gain(+)/Loss(-); "
            "net_income = Net Income / Profit After Tax (PAT) / Net Profit for the Period; "
            "operating_cash_flow = Cash Flow from Operating Activities / Net Cash from Operations (often 6M/9M cumulative!); "
            "capex = Capital Expenditures / Purchase of Property, Plant & Equipment (PPE); "
            "free_cash_flow = Reported or Adjusted Free Cash Flow; "
            "inventory = Inventories / InventoryNet; "
            "accounts_receivable = Accounts Receivable / Trade Receivables; "
            "cash_and_equivalents = Cash & Cash Equivalents; "
            "total_debt = Total Debt / Total Borrowings (Long-Term + Short-Term); "
            "eps = Diluted EPS / Basic & Diluted Earnings Per Share; "
            "deferred_revenue = Deferred Revenue / Unearned Revenue / Contract Liabilities; "
            "sbc = Stock-Based Compensation / Share-Based Payment Expense; "
            "guidance_revenue = Forward Revenue Guidance."
        )
    )
    label: str
    current_value: Optional[float] = None
    prior_value: Optional[float] = None
    current_raw: Optional[str] = Field(
        default=None,
        description="Exact raw printed text for current value, e.g. '1,45,463' or '(1,250.5)' or '₹612.0 Cr'.",
    )
    prior_raw: Optional[str] = Field(
        default=None,
        description="Exact raw printed text for prior comparable value.",
    )
    unit: str = Field(description="Normalized unit, e.g. 'USD M', 'INR Cr', 'INR Lakh', 'USD/share', 'INR/share', '%'")
    basis: BasisType = Field(
        default="consolidated",
        description="Statement basis: 'consolidated' (default) or 'standalone'. NEVER mix bases.",
    )
    period_months: int = Field(
        default=3,
        ge=1,
        le=12,
        description="Length of the period in months: 3 = single quarter, 6 = half-year YTD, 9 = 9M YTD, 12 = full year.",
    )
    period_label: str = Field(default="Current Quarter vs Same Quarter Prior Year (YoY)")
    source_section: str = Field(default="Income Statement / MD&A")
    page_number: Optional[int] = Field(default=None, description="1-indexed page number where row appears.")
    source_row: str = Field(
        default="",
        description="VERBATIM row copied directly from the filing containing both current and prior numbers.",
    )
    included_in_operating_income: Optional[bool] = Field(
        default=None,
        description=(
            "For key='exceptional_items' only: true if reported operating_income INCLUDES these exceptional items "
            "(so we must subtract them to get ex-exceptional EBIT); false if reported operating_income is already "
            "before exceptional items."
        ),
    )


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
    sector: SectorType = Field(
        default="general",
        description="Company sector: it_services, saas, retail, manufacturing_ev, consumer, banks_nbfc, or general.",
    )
    statement_basis: BasisType = Field(
        default="consolidated",
        description="Primary basis extracted for this entire filing: consolidated (default) or standalone.",
    )
    currency: str = Field(description="USD or INR")
    period: str
    executive_summary_analyst: str
    executive_summary_simple: str
    metrics: list[FinancialMetricRaw]
    claims: list[ExecutiveClaim]
    prior_promises: list[PriorPromise] = Field(default_factory=list)
    hedging_terms_detected: list[str] = Field(default_factory=list)
    has_audio_tone_signals: bool = False
    voice_forensics: Optional[VoiceForensics] = None


class VerifiedMetric(BaseModel):
    key: str
    label: str
    current_value: Optional[float] = None
    prior_value: Optional[float] = None
    current_raw: Optional[str] = None
    prior_raw: Optional[str] = None
    unit: str
    basis: BasisType = "consolidated"
    period_months: int = 3
    delta_abs: Optional[float] = None
    delta_pct: Optional[float] = None
    period_label: str
    source_section: str
    page_number: Optional[int] = None
    source_row: str = ""
    included_in_operating_income: Optional[bool] = None
    verified_in_source: bool = True
    verification_note: str = ""
    formula: str
    verified_by_python: bool = True
    signal: Literal["positive", "negative", "neutral", "warning"] = "neutral"


class ForensicCheckResult(BaseModel):
    check_id: str
    title: str
    severity: CheckStatus
    metric_summary: str
    formula: str
    simple_note: str
    analyst_note: str
    verified_by_python: bool = True
    weight: int = 0
    reason: str = ""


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
    confidence: Literal["high", "medium", "low", "HIGH", "MEDIUM", "LOW"]
    limitation_note: str
    # Anti-bias & span-level grounding fields (FinRobot / SEC-RAG / Dual-Lens)
    verbatim_quote: str = Field(
        default="",
        description="Exact verbatim substring from the filing supporting or contradicting the claim.",
    )
    section_anchor: str = Field(
        default="",
        description="Exact page/section anchor in the filing (e.g. 'Page 2 · Condensed Financial Statements').",
    )
    falsifier: str = Field(
        default="",
        description="Mandatory falsifier: legitimate business context or metric that would prove this concern wrong.",
    )
    accounting_nuance: Optional[str] = Field(
        default=None,
        description="Distinguishes GAAP/Ind-AS non-cash charges (SBC/ESOP, convertible note/SAFE revaluation) from cash burn.",
    )
    metric_id: Optional[str] = Field(
        default=None,
        description="Verified verifier.py metric key or check_id this card anchors to.",
    )


# Backwards- and spec-compatible alias for receipt cards
FlagCard = ForensicFlagDraft


class DebatePoint(BaseModel):
    headline: str
    evidence: str
    supporting_metric: str
    simple_takeaway: str
    # Adversarial symmetry citation: must reference a verifier.py metric/check ID or Grounding URL
    citation_ref: str = Field(
        default="",
        description="Verified verifier.py metric key/check_id or Google Search Grounding URL.",
    )
    citation_type: Literal["verified_metric", "grounding_url", "filing_span"] = "verified_metric"
    verbatim_span: str = ""


class DebateNarrativePayload(BaseModel):
    """Gemini writes debate narrative ONLY — bull_score / bear_score are computed by Python."""
    verdict_analyst: str
    verdict_simple: str
    what_proves_bull_wrong: list[str]
    what_proves_bear_wrong: list[str]
    bull_points: list[DebatePoint]
    bear_points: list[DebatePoint]


class DebateArbiter(BaseModel):
    bull_score: Optional[int] = Field(default=None, ge=0, le=100)
    bear_score: Optional[int] = Field(default=None, ge=0, le=100)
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
    # Span-level grounding (SEC-RAG / FinBen pattern)
    verbatim_quote: str = ""
    confidence: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    limitation_note: str = ""


class AcousticShiftItem(BaseModel):
    """Intra-speaker vocal/evasion comparison ONLY — explicitly accent- and culture-neutral."""
    speaker_role: str = Field(description="e.g. 'CEO', 'CFO', 'CTO'")
    timestamp: str = Field(description="Timestamp in the audio clip, e.g. '01:42'")
    metric_challenged: str = Field(description="Financial metric or commitment challenged by the analyst")
    baseline_vs_qa_shift: str = Field(
        description=(
            "Intra-speaker comparison ONLY: unscripted Q&A phrasing/hesitation/pace shift relative to "
            "that SAME speaker's scripted opening remarks. Never evaluate accent, nationality, or natural pace."
        )
    )
    evasion_type: Literal["DIRECT_ANSWER", "METRIC_PIVOT", "NON_ANSWER", "VOCAL_HESITATION"]
    verbatim_excerpt: str = Field(description="Exact words spoken in the audio excerpt")
    contradicting_metric_id: Optional[str] = Field(
        default=None,
        description="Optional verified verifier.py metric key or check_id that contradicts the answer.",
    )


class VoiceForensics(BaseModel):
    """Multimodal earnings-call audio forensics extracted natively via Gemini."""
    audio_analyzed: bool = False
    baseline_methodology: str = (
        "Accent-Neutral Intra-Speaker Baseline: compares each speaker's unscripted Q&A responses "
        "solely against their own scripted opening remarks."
    )
    speaker_baselines: list[str] = Field(default_factory=list)
    shifts: list[AcousticShiftItem] = Field(default_factory=list)
    summary_note: str = ""
    limitation_note: str = (
        "Vocal hesitation and metric pivots are NOT proof of deception. "
        "Accents, non-native phrasing, and natural speaking pace are explicitly excluded from scoring."
    )


class DebateTurn(BaseModel):
    """Single turn in the synthesized Bull vs. Bear cross-examination audio debate."""
    turn_index: int
    speaker: Literal["Bull", "Bear"]
    role_label: str = Field(description="e.g. 'Company CFO (Bull)' or 'Forensic Short-Seller (Bear)'")
    text: str
    cited_metric_or_card_id: str = Field(
        description="Specific verified metric ID, check_id, or receipt card reference cited in this turn."
    )
    start_sec: float = 0.0
    end_sec: float = 0.0


class DebateAudioResponse(BaseModel):
    """Response for POST /api/debate/audio/{analysis_id}."""
    analysis_id: str
    title: str = "Bull vs. Bear Cross-Examination"
    turns: list[DebateTurn]
    audio_base64: str = ""
    mime_type: str = "audio/wav"
    duration_estimate_sec: float = 0.0
    tts_status: Literal["gemini_tts", "script_only"] = "script_only"
    tts_model: Optional[str] = None
    note: str = ""
    pipeline_trace: list[PipelineStep] = Field(default_factory=list)


class ForensicSynthesisPayload(BaseModel):
    """
    Explanation-only payload from Gemini.
    NO scores (kaipo_score / bull_score / bear_score / verdict_label) are ever produced by the LLM!
    """
    headline_analyst: str
    headline_simple: str
    flags: list[ForensicFlagDraft]
    debate: DebateNarrativePayload
    promise_audit: list[PromiseAuditItem] = Field(default_factory=list)
    data_limitations: list[str] = Field(default_factory=list)


class HonestyClaimResult(BaseModel):
    speaker: str
    quote: str
    topic: str
    mapped_checks: list[str] = Field(default_factory=list)
    test_status: Literal["supported", "partly_contradicted", "contradicted", "untestable"]
    penalty: Optional[float] = None
    reason: str


class HonestyScoreDetail(BaseModel):
    score: Optional[int] = Field(default=None, ge=0, le=100)
    status_label: str
    testable_count: int = 0
    untestable_count: int = 0
    contradiction_sum: float = 0.0
    claim_results: list[HonestyClaimResult] = Field(default_factory=list)
    untestable_claims: list[ExecutiveClaim] = Field(default_factory=list)
    fcf_reconciliation_check: Optional[ForensicCheckResult] = None


class HealthScoreDetail(BaseModel):
    score: Optional[int] = Field(default=None, ge=0, le=100)
    status_label: str
    verdict_label: str
    ran_weight: int = 0
    applicable_weight: int = 0
    coverage_ratio: float = 0.0
    ran_count: int = 0
    applicable_count: int = 0
    coverage_text: str = "0 of 0 applicable checks"


class TrendPoint(BaseModel):
    period_label: str
    end_date: str
    value: Optional[float] = None
    yoy_delta: Optional[float] = None
    derived_from_cumulative: bool = False
    basis: BasisType = "consolidated"


class MetricTrend(BaseModel):
    metric_key: str
    label: str
    unit: str
    points: list[TrendPoint] = Field(default_factory=list)
    latest_yoy_delta: Optional[float] = None
    direction: Literal["improving", "deteriorating", "flat", "not_enough_history"] = "not_enough_history"
    streak_quarters: int = 0
    summary: str = "Not enough history"


class TrendsResult(BaseModel):
    status: Literal["ok", "not_enough_history"]
    basis: BasisType = "consolidated"
    quarter_count: int = 0
    source: str = "none"
    note: str = "Not enough history"
    metrics: list[MetricTrend] = Field(default_factory=list)


class AnalystObservation(BaseModel):
    headline: str
    metric_keys: list[str]
    periods: list[str]
    reading: Literal["seasonal", "one-off", "possible problem", "unclear"]
    explanation: str
    what_would_confirm: str


class AnalystViewDraft(BaseModel):
    observations: list[AnalystObservation] = Field(default_factory=list, max_length=5)


class AnalystView(BaseModel):
    enabled: bool = True
    label: str = "Interpretation only — does not affect any score. May vary between runs."
    model: Optional[str] = None
    observations: list[AnalystObservation] = Field(default_factory=list)
    rejected_count: int = 0
    rejected_reasons: list[str] = Field(default_factory=list)
    cached: bool = False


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
    sector: SectorType = "general"
    sector_supported: bool = True
    statement_basis: BasisType = "consolidated"
    currency: str
    period: str
    # Existing API field kept intact: equals health_score (None when insufficient data)
    kaipo_score: Optional[int] = None
    verdict_label: str
    headline_analyst: str
    headline_simple: str
    executive_summary_analyst: str
    executive_summary_simple: str
    metrics: list[VerifiedMetric]
    unverified_metrics: list[VerifiedMetric] = Field(default_factory=list)
    python_checks: list[ForensicCheckResult]
    flags: list[ForensicFlagDraft]
    claims: list[ExecutiveClaim]
    debate: DebateArbiter
    promise_audit: list[PromiseAuditItem]
    grounding: GroundingResult
    hedging_terms_detected: list[str]
    hedging_scorecard: Optional[HedgingScorecard] = None
    voice_forensics: Optional[VoiceForensics] = None
    # New transparent, explainable scoring fields
    health_score: Optional[int] = None
    health_detail: Optional[HealthScoreDetail] = None
    honesty_score: Optional[int] = None
    honesty_detail: Optional[HonestyScoreDetail] = None
    rulebook_version: str = ""
    rulebook_disclaimer: str = (
        "Scoring weights, thresholds, and claim mappings in rulebook.py are transparent design choices, "
        "not research results or investment advice."
    )
    extraction_model: Optional[str] = None
    extraction_cache_hit: bool = False
    extraction_used_fallback: bool = False
    trends: Optional[TrendsResult] = None
    analyst_view: Optional[AnalystView] = None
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
    # Optional debate turn context when asking mid-debate ("Stop & Ask a Question")
    debate_turn_index: Optional[int] = None
    debate_speaker: Optional[str] = None
    debate_turn_text: Optional[str] = None
    debate_cited_ref: Optional[str] = None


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
    include_analyst_view: bool = True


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


class AllocationRequest(BaseModel):
    amount: float = Field(gt=0, description="Illustrative budget to allocate (must be > 0).")
    currency: Literal["USD", "INR"] = "USD"
    companies: list[str] = Field(
        min_length=1,
        max_length=5,
        description="1 to 5 company names or stock tickers (US or Indian .NS/.BO).",
    )
    enable_search: bool = True
    use_extraction_cache: bool = True


class AllocationItem(BaseModel):
    input_name: str
    resolved_name: str = ""
    ticker: str = ""
    market: Optional[Literal["US", "IN"]] = None
    period: str = ""
    status: Literal["allocated", "excluded", "error"]
    health_score: Optional[int] = None
    honesty_score: Optional[int] = None
    verdict_label: str = ""
    quality_score: Optional[float] = None
    allocation_pct: float = 0.0
    allocation_amount: float = 0.0
    rationale: str = ""
    key_risks: list[str] = Field(default_factory=list)
    grounding_sources: list[GroundingSource] = Field(default_factory=list)
    grounding_status: str = ""
    analysis_id: Optional[str] = None
    source_mode: str = ""
    limitations: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class AllocationResponse(BaseModel):
    allocation_id: str
    amount: float
    currency: Literal["USD", "INR"]
    items: list[AllocationItem]
    total_allocated: float
    unallocated_cash: float
    methodology: str
    disclaimer: str = (
        "Research / simulation only — NOT investment, financial, legal, or trading advice. "
        "Illustrative weights are computed deterministically from KaiPo's Health and Honesty scores "
        "with diversification caps; past filings do not predict future returns."
    )
    generated_at: str
